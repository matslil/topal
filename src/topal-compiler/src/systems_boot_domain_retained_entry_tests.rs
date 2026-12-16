//! Closed object and ordinary host data-copy evidence, not exception execution.
use super::*;
use object::{Object as _, ObjectSection, ObjectSymbol, RelocationTarget};
use std::{
    fs,
    path::{Path, PathBuf},
    process::Command,
};

fn work() -> PathBuf {
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let path = Path::new(env!("CARGO_MANIFEST_DIR")).join(format!(
        "../../linux-kernel/.cache/x86_64/retained-entry-component-{}-{nonce}",
        std::process::id()
    ));
    fs::create_dir_all(&path).unwrap();
    path
}

#[test]
fn retained_entry_closed_vectors_separate_landing_and_retain_before_compiled_calls() {
    let bytes = vectors().unwrap();
    let proof = inspect(&bytes).unwrap();
    assert!(super::super::inspect_vectors(&bytes).is_err());
    assert!(super::super::entry_anchor::inspect_vectors(&bytes).is_err());
    let file = object::File::parse(bytes.as_slice()).unwrap();
    let symbols = file
        .symbols()
        .filter(|s| s.is_definition())
        .collect::<Vec<_>>();
    assert_eq!(symbols.len(), 260);
    let table = file.symbol_by_name(super::super::TABLE).unwrap();
    let section = file
        .section_by_index(table.section_index().unwrap())
        .unwrap();
    assert_eq!(table.size(), 8192);
    let raw = section.data().unwrap();
    let jumps = section.relocations().collect::<Vec<_>>();
    assert_eq!(jumps.len(), 256);
    for vector in 0..256u64 {
        let s = file
            .symbol_by_name(&super::super::vector_name(vector))
            .unwrap();
        assert_eq!((s.address(), s.size()), (vector * 32, 32));
        let block = &raw[vector as usize * 32..vector as usize * 32 + 32];
        assert_eq!(&block[..2], &[0xfc, 0xfa]);
        let error = super::super::ERROR_VECTORS.contains(&vector);
        let at = if error {
            2
        } else {
            assert_eq!(&block[2..4], &[0x6a, 0]);
            4
        };
        assert_eq!(block[at], 0x68);
        assert_eq!(&block[at + 1..at + 5], &(vector as u32).to_le_bytes());
        assert_eq!(&block[at + 5..at + 9], &[0x48, 0x89, 0xe6, 0xbf]);
        assert_eq!(&block[at + 9..at + 13], &(vector as u32).to_le_bytes());
        assert_eq!(&block[at + 13..at + 17], &[0x4c, 0x89, 0xfa, 0xe9]);
        assert!(block[at + 21..].iter().all(|byte| *byte == 0x90));
        let (offset, jump) = &jumps[vector as usize];
        assert_eq!(*offset, vector * 32 + at as u64 + 17);
        assert_eq!(jump.addend(), -4);
        assert_eq!(jump.size(), 32);
        let RelocationTarget::Symbol(target) = jump.target() else {
            panic!("not a symbol")
        };
        assert_eq!(
            file.symbol_by_index(target).unwrap().name().unwrap(),
            DISPATCH
        );
    }
    let common = file.symbol_by_name(DISPATCH).unwrap();
    let section = file
        .section_by_index(common.section_index().unwrap())
        .unwrap();
    let code = section.data().unwrap();
    assert_eq!(code.len(), 35);
    assert_eq!(common.size(), 35);
    assert_eq!(code[0], 0xe8);
    assert_eq!(&code[5..10], &[0x48, 0x85, 0xc0, 0x74, 21]);
    assert_eq!(
        10 + code[9] as u64,
        file.symbol_by_name(STOP).unwrap().address()
    );
    assert_eq!(
        &code[10..21],
        &[
            0x48, 0x89, 0xc6, 0x48, 0x89, 0xc4, 0x48, 0x83, 0xe4, 0xf0, 0xe8
        ]
    );
    assert_eq!(&code[25..27], &[0x0f, 0x0b]);
    assert_eq!(&code[31..], &[0xfa, 0xf4, 0xeb, 0xfd]);
    assert_eq!(35i64 + (code[34] as i8) as i64, 32); // HLT repeat, no stack access.
    let references = section
        .relocations()
        .map(|(at, r)| {
            let RelocationTarget::Symbol(target) = r.target() else {
                panic!("not a symbol")
            };
            (
                at,
                file.symbol_by_index(target)
                    .unwrap()
                    .name()
                    .unwrap()
                    .to_owned(),
            )
        })
        .collect::<Vec<_>>();
    assert_eq!(
        references,
        vec![
            (1, COPY.into()),
            (21, super::super::entry_anchor::ENTRY.into())
        ]
    );
    let copier = file.symbol_by_name(COPY).unwrap();
    let section = file
        .section_by_index(copier.section_index().unwrap())
        .unwrap();
    assert_eq!(section.relocations().count(), 0);
    let code = section.data().unwrap();
    assert_eq!(code, &copy_code());
    assert_eq!(code.len(), 71);
    assert_eq!(
        &code[..11],
        &[0x48, 0x83, 0x7e, 48, 0, 0x74, 61, 0x48, 0x8d, 0x46, 128]
    );
    assert_eq!(&code[68..], &[0x31, 0xc0, 0xc3]);
    for (i, offset) in (0..56u8).step_by(8).enumerate() {
        assert_eq!(
            &code[11 + i * 8..19 + i * 8],
            &[0x48, 0x8b, 0x4e, offset, 0x48, 0x89, 0x48, offset]
        );
    }
    assert_eq!(code[67], 0xc3);
    // An abandoned landing may change. The first retained frame and every
    // compiled stack byte are below top-128 and cannot overlap those writes.
    assert_eq!(4096 - 56 - 128, 3912);
    assert!(4096 - 64 > 4096 - 128);
    let mut rejected = 0;
    for s in [table, common, copier] {
        let section = file.section_by_index(s.section_index().unwrap()).unwrap();
        let (start, _) = section.file_range().unwrap();
        for delta in [0, s.size() / 2, s.size() - 1] {
            let mut changed = bytes.clone();
            changed[(start + delta) as usize] ^= 1;
            assert!(inspect(&changed).is_err());
            rejected += 1;
        }
    }
    let directory = work();
    fs::write(directory.join(format!("{ROLE}.o")), &bytes).unwrap();
    let tools = crate::LlvmTools::discover(None).unwrap();
    let error =
        crate::systems_tail_linked::prepare(&tools, &directory.join(format!("{ROLE}.o")), ROLE)
            .err()
            .unwrap();
    assert!(error.to_string().contains("unqualified object role"));
    let output = Command::new(tools.tool_path("llvm-objdump"))
        .args(["-d", "--no-show-raw-insn"])
        .arg(directory.join(format!("{ROLE}.o")))
        .output()
        .unwrap();
    assert!(output.status.success());
    fs::write(directory.join("disassembly.txt"), output.stdout).unwrap();
    fs::write(
        directory.join("component-proof.json"),
        serde_json::to_vec_pretty(&serde_json::json!({
        "passed":true,"object":proof,"changed_generated_object_controls":rejected,
        "actual_vm_runs":0,"image_selected":false,"image_role_refused":true}))
        .unwrap(),
    )
    .unwrap();
    eprintln!("retained entry component: {}", directory.display());
}

fn host_object(code: &[u8]) -> Vec<u8> {
    let mut file = Object::new(BinaryFormat::Elf, Architecture::X86_64, Endianness::Little);
    let section = file.add_section(
        Vec::new(),
        b".text.topal.retain.host".to_vec(),
        SectionKind::Text,
    );
    file.append_section_data(section, code, 16);
    symbol(
        &mut file,
        COPY,
        SymbolSection::Section(section),
        0,
        code.len() as u64,
        SymbolScope::Linkage,
    );
    file.add_section(Vec::new(), b".note.GNU-stack".to_vec(), SectionKind::Other);
    file.write().unwrap()
}

#[test]
fn retained_entry_actual_leaf_copies_exactly_or_rejects_without_stores_in_host_buffers() {
    let directory = work();
    let source = directory.join("host.c");
    fs::write(&source,format!(r#"#include <stdint.h>
#include <stdio.h>
#include <string.h>
extern uintptr_t {COPY}(uint64_t,const uint64_t *);
static uint64_t original[160],actual[160],expected[160];
int main(void) {{
 unsigned copied=0,rejected=0;
 const uint64_t selectors[]={{0,24,35,65535,UINT64_MAX}};
 for(unsigned seed=0;seed<4;seed++)for(unsigned vector=0;vector<256;vector++)
 for(unsigned s=0;s<5;s++) {{
  for(unsigned i=0;i<160;i++)original[i]=((uint64_t)(i+1)<<40)^((uint64_t)seed<<32)^UINT64_C(0xfedcba9800);
  uint64_t *frame=actual+80;
  original[80]=vector; original[81]=seed; original[82]=UINT64_MAX;
  original[83]=16;original[84]=UINT64_C(0x602);original[85]=1;original[86]=selectors[s];
  memcpy(actual,original,sizeof actual);memcpy(expected,original,sizeof expected);
  if(selectors[s])memcpy(expected+64,original+80,56);
  uintptr_t result={COPY}(vector,frame);
  if(result!=(selectors[s]?(uintptr_t)(actual+64):0))return 1;
  if(memcmp(actual,expected,sizeof actual))return 2;
  if(selectors[s])copied++;else rejected++;
 }}
 printf("{{\"passed\":true,\"cases\":%u,\"copied\":%u,\"rejected\":%u,\"native_exception_execution\":false}}\n",copied+rejected,copied,rejected);
 return 0;
}}
"#)).unwrap();
    let actual = copy_code();
    let mut variants = vec![("actual", actual.clone())];
    for (name, at, from, to) in [
        ("missing-rejection", 5, 0x74, 0x75),
        ("wrong-frame-offset", 10, 128, 136),
        ("wrong-first-field", 14, 0, 8),
        ("wrong-last-field", 66, 48, 40),
        ("missing-copy", 15, 0x48, 0x90),
    ] {
        let mut bad = actual.clone();
        assert_eq!(bad[at], from);
        bad[at] = to;
        variants.push((name, bad));
    }
    let mut bad_count = 0;
    let mut result = serde_json::Value::Null;
    for (name, bytes) in variants {
        let path = directory.join(format!("{name}.o"));
        let executable = directory.join(name);
        fs::write(&path, host_object(&bytes)).unwrap();
        let compiled = Command::new("cc")
            .args([
                "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-fno-pie", "-no-pie",
            ])
            .arg(&source)
            .arg(&path)
            .arg("-o")
            .arg(&executable)
            .output()
            .unwrap();
        assert!(
            compiled.status.success(),
            "{}",
            String::from_utf8_lossy(&compiled.stderr)
        );
        let run = Command::new(&executable).output().unwrap();
        fs::write(directory.join(format!("{name}.stdout")), &run.stdout).unwrap();
        if name == "actual" {
            assert!(run.status.success());
            result = serde_json::from_slice(&run.stdout).unwrap();
            assert_eq!(result["cases"], 5120);
            assert_eq!(result["copied"], 4096);
            assert_eq!(result["rejected"], 1024);
        } else {
            assert!(!run.status.success(), "{name} was not detected");
            bad_count += 1;
        }
    }
    result["executed_malformed_generated_leaf_controls"] = bad_count.into();
    result["hardware_frame_producer_qualified"] = false.into();
    result["stack_pivot_executed"] = false.into();
    result["privileged_instructions_executed"] = false.into();
    fs::write(
        directory.join("host-proof.json"),
        serde_json::to_vec_pretty(&result).unwrap(),
    )
    .unwrap();
    eprintln!("retained entry host: {}", directory.display());
}

#[test]
#[ignore = "fresh preceding image construction; no new component selection or VM execution"]
fn retained_entry_preserves_all_three_preceding_record_reentry_images() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let receipt: serde_json::Value = serde_json::from_slice(
        &fs::read(root.join("linux-kernel/tools/user-memory/results/stage-4-record-reentry.json"))
            .unwrap(),
    )
    .unwrap();
    for (case, label) in super::super::record_reentry::Case::ALL.into_iter().zip([
        "before-record",
        "partial-record",
        "before-ack",
    ]) {
        let build = super::super::native_tests::prepare_record_reentry_fixture(case);
        for name in ["kernel.elf", "bzImage"] {
            let bytes = fs::read(build.join(name)).unwrap();
            let fact = &receipt["cases"][label]["artifacts"][name];
            assert_eq!(
                crate::artifact::sha256(&bytes),
                fact["sha256"].as_str().unwrap()
            );
            assert_eq!(bytes.len() as u64, fact["bytes"].as_u64().unwrap());
        }
        eprintln!("retained entry preserved {label}: {}", build.display());
    }
}

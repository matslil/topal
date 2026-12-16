//! Component preservation and ordinary host geometry; no native evidence.
use super::*;
use object::{RelocationTarget, SymbolKind};
use std::{
    fs,
    path::{Path, PathBuf},
    process::Command,
};
fn owners() -> Owners {
    use crate::{systems_frame_ownership::Purpose as P, systems_user_extent::Owner};
    let values = [
        (5, 1, P::BootstrapHierarchy),
        (5, 1, P::StaticImageHierarchy),
        (1, 1, P::StaticImageLeaf),
        (503, 1, P::StaticImagePayload),
        (2, 2, P::StaticImageStack),
    ]
    .into_iter()
    .enumerate()
    .map(|(slot, (count, pins, purpose))| Owner {
        slot: slot as u64,
        count,
        alignment: 1,
        pins,
        purpose,
    })
    .collect::<Vec<_>>();
    Owners {
        root_object_sha256: "a".repeat(64),
        token_bytes: 120,
        bootstrap: values[0],
        roles: values[1..].try_into().unwrap(),
    }
}
fn work(label: &str) -> PathBuf {
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let path = Path::new(env!("CARGO_MANIFEST_DIR")).join(format!(
        "../../linux-kernel/.cache/x86_64/retained-native-{label}-{}-{nonce}",
        std::process::id()
    ));
    fs::create_dir_all(&path).unwrap();
    path
}
fn compile(role: &str, text: &str, tools: &crate::LlvmTools, work: &Path) -> (Vec<u8>, String) {
    crate::systems_frame_publication::compile(role, text, tools, work).unwrap();
    (
        fs::read(work.join(format!("{role}.o"))).unwrap(),
        fs::read_to_string(work.join(format!("{role}-disassembly.stdout.log"))).unwrap(),
    )
}
fn references(file: &object::File<'_>, section: &object::Section<'_, '_>) -> Vec<String> {
    section
        .relocations()
        .map(|(offset, r)| {
            let RelocationTarget::Symbol(index) = r.target() else {
                panic!("not a symbol")
            };
            let target = file.symbol_by_index(index).unwrap();
            let name = if target.kind() == SymbolKind::Section {
                file.section_by_index(target.section_index().unwrap())
                    .unwrap()
                    .name()
                    .unwrap()
                    .to_owned()
            } else {
                target.name().unwrap().to_owned()
            };
            format!("{offset}:{name}:{}:{:?}", r.addend(), r.flags())
        })
        .collect()
}
#[test]
fn retained_native_components_bind_four_cases_and_preserve_unaffected_functions() {
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = work("component");
    let old_text = super::super::returned_terminal::runtime(&owners()).unwrap();
    let (old, old_dis) = compile(
        super::super::returned_terminal::ROLE,
        &old_text,
        &tools,
        &work,
    );
    let old_proof = super::super::returned_terminal::inspect(&old, &old_dis).unwrap();
    let previous = object::File::parse(old.as_slice()).unwrap();
    let (adapter, dis) = compile(ADAPTER, &adapter().unwrap(), &tools, &work);
    let adapter_proof = inspect_adapter(&adapter, &dis).unwrap();
    let mut cases = vec![];
    for case in Case::ALL {
        let directory = work.join((case as u8).to_string());
        fs::create_dir(&directory).unwrap();
        let text = runtime(&owners(), case).unwrap();
        assert_eq!(text.matches("  %wanted = sub i64 %top,184\n").count(), 1);
        assert_eq!(
            text.matches("ptr @topal_x86_participant_slots_v1 to i64),32584\n")
                .count(),
            1
        );
        assert!(!text.contains("  %wanted = sub i64 %top,56\n"));
        let (bytes, dis) = compile(ROLE, &text, &tools, &directory);
        let proof = inspect(&bytes, &dis).unwrap();
        assert_eq!(proof["retained_native"], contract(case));
        assert!(super::super::record_reentry::inspect(&bytes, &dis).is_err());
        assert!(super::super::returned_terminal::inspect(&bytes, &dis).is_err());
        let combined = proof["conservative_stack_bytes"].as_u64().unwrap()
            + adapter_proof["adapter_stack_bytes"].as_u64().unwrap();
        assert!(combined <= 3968);
        let current = object::File::parse(bytes.as_slice()).unwrap();
        let mut kept = vec![];
        for s in previous
            .symbols()
            .filter(|s| s.is_definition() && s.kind() == SymbolKind::Text)
        {
            let name = s.name().unwrap();
            if ["d.frame", "d.record", OBSERVE].contains(&name) {
                continue;
            }
            let now = current.symbol_by_name(name).unwrap();
            let a = previous
                .section_by_index(s.section_index().unwrap())
                .unwrap();
            let b = current
                .section_by_index(now.section_index().unwrap())
                .unwrap();
            assert_eq!(a.data().unwrap(), b.data().unwrap(), "code changed: {name}");
            let mut expected_references = references(&previous, &a);
            if name == "e.snapshot" {
                let before = ":topal_x86_participant_slots_v1:32712:";
                assert_eq!(
                    expected_references
                        .iter()
                        .filter(|v| v.contains(before))
                        .count(),
                    1
                );
                expected_references = expected_references
                    .into_iter()
                    .map(|v| v.replace(before, ":topal_x86_participant_slots_v1:32584:"))
                    .collect();
            }
            assert_eq!(
                expected_references,
                references(&current, &b),
                "references changed: {name}"
            );
            assert_eq!(old_proof["calls"][name], proof["calls"][name]);
            assert_eq!(old_proof["frames"][name], proof["frames"][name]);
            if name != "e.snapshot" {
                kept.push(name.to_owned());
            }
        }
        let mut negative = 0;
        let header = format!(
            "define internal void @{}(i64 %stage,i64 %slot) nounwind noinline noredzone noimplicitfloat {{\n",
            case.helper()
        );
        for (label, from, to) in [
            (
                "extra-fault",
                "\"ud2\"".to_owned(),
                "\"ud2; ud2\"".to_owned(),
            ),
            (
                "shared-predicate",
                header.clone(),
                header.clone()
                    + "  store volatile i64 1,ptr @topal_x86_returned_phase_storage_v1,align 8\n",
            ),
            (
                "pointer-predicate",
                header.clone(),
                header.clone()
                    + "  %foreign = inttoptr i64 %slot to ptr\n  store volatile i64 1,ptr %foreign,align 8\n",
            ),
        ] {
            assert_eq!(text.matches(&from).count(), 1);
            let role = format!("retained-native-bad-{label}");
            let (bad, dis) = compile(&role, &text.replacen(&from, &to, 1), &tools, &directory);
            assert!(inspect(&bad, &dis).is_err());
            negative += 1;
        }
        cases.push(
            serde_json::json!({"case":case as u8,"proof":proof,"preserved_functions":kept,
            "combined_stack_bytes":combined,"compiled_negative_controls":negative}),
        );
    }
    let vectors = super::super::retained_entry::vectors().unwrap();
    let vector_proof = inspect_vectors(&vectors).unwrap();
    fs::write(
        work.join("component-proof.json"),
        serde_json::to_vec_pretty(&serde_json::json!({
        "passed":true,"cases":cases,"adapter":adapter_proof,"vectors":vector_proof,
        "new_vm_runs":0,"native_qualified":false}))
        .unwrap(),
    )
    .unwrap();
    eprintln!("retained native component: {}", work.display());
}

fn function(text: &str, name: &str) -> String {
    let header = text
        .lines()
        .find(|line| line.starts_with("define ") && line.contains(&format!("@{name}(")))
        .unwrap();
    let start = text.find(header).unwrap();
    let end = start + text[start..].find("\n}\n").unwrap() + 3;
    text[start..end].replacen("define internal", "define", 1) + "\n"
}

#[test]
fn retained_native_actual_predicates_select_only_their_stage_and_bsp_arguments() {
    let tools = crate::LlvmTools::discover(None).unwrap();
    let directory = work("predicate");
    let mut controls = 0;
    for case in Case::ALL {
        let full = runtime(&owners(), case).unwrap();
        let record = if matches!(case, Case::BeforeRecord | Case::PartialRecord) {
            Some(case as u8)
        } else {
            None
        };
        let observer = if case == Case::BeforeAck {
            Some(2)
        } else if case == Case::AfterComplete {
            Some(4)
        } else {
            None
        };
        for (gate, name, selected) in [
            ("record", case.helper(), record),
            ("observer", OBSERVE, observer),
        ] {
            let text = format!(
                "declare void @{PROBE}() noreturn\n{}\n",
                function(&full, name)
            );
            let prefix = format!("{}-{gate}", case as u8);
            let source = directory.join(format!("{prefix}.c"));
            let expected =
                selected.map_or("0".to_owned(), |stage| format!("kind=={stage} && slot==0"));
            fs::write(
                &source,
                format!(
                    r#"#include <stdint.h>
#include <stdlib.h>
extern void gate(uint64_t,uint64_t) __asm__("{name}");
static int expected;
void probe(void) __asm__("{PROBE}") __attribute__((noreturn));
void probe(void){{_Exit(expected?0:1);}}
int main(int argc,char **argv){{
 if(argc!=3)return 2;
 uint64_t kind=strtoull(argv[1],0,10),slot=strtoull(argv[2],0,10);
 expected={expected};gate(kind,slot);return expected?1:0;
}}
"#
                ),
            )
            .unwrap();
            let mut variants = vec![("actual", text.clone(), false)];
            if let Some(stage) = selected {
                let argument = if gate == "record" { "stage" } else { "kind" };
                let from = format!("%{argument},{stage}");
                assert_eq!(text.matches(&from).count(), 1);
                variants.push((
                    "wrong-stage",
                    text.replacen(&from, &format!("%{argument},{}", stage + 1), 1),
                    true,
                ));
                variants.push(("wrong-bsp", text.replacen("%slot,0", "%slot,1", 1), true));
            }
            for (label, text, bad) in variants {
                let input = directory.join(format!("{prefix}-{label}.ll"));
                let object = input.with_extension("o");
                let exe = directory.join(format!("{prefix}-{label}"));
                fs::write(&input, text).unwrap();
                let output = Command::new(tools.tool_path("llc"))
                    .args(["-filetype=obj", "-O2", "-mtriple=x86_64-unknown-linux-gnu"])
                    .arg(input)
                    .arg("-o")
                    .arg(&object)
                    .output()
                    .unwrap();
                assert!(output.status.success());
                let output = Command::new("cc")
                    .args([
                        "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-fno-pie", "-no-pie",
                    ])
                    .arg(&source)
                    .arg(object)
                    .arg("-o")
                    .arg(&exe)
                    .output()
                    .unwrap();
                assert!(output.status.success());
                let mut failed = 0;
                for kind in 0..6 {
                    for slot in [0, 1, 2, u64::MAX] {
                        let status = Command::new(&exe)
                            .arg(kind.to_string())
                            .arg(slot.to_string())
                            .status()
                            .unwrap();
                        assert!(status.code().is_some_and(|code| matches!(code, 0 | 1)));
                        if !status.success() {
                            failed += 1;
                        }
                    }
                }
                assert_eq!(failed > 0, bad);
                if bad {
                    controls += 1;
                }
            }
        }
    }
    assert_eq!(controls, 8);
    fs::write(directory.join("predicate-proof.json"),b"{\"passed\":true,\"assumed_admitted_arguments\":true,\"cases\":192,\"executed_negative_controls\":8,\"test_only_linkage_export\":true,\"new_vm_runs\":0,\"native_kernel_qualification\":false}\n").unwrap();
    eprintln!("retained native predicate: {}", directory.display());
}
#[test]
fn retained_native_actual_frame_predicate_accepts_retained_and_refuses_landing_under_assumptions() {
    let tools = crate::LlvmTools::discover(None).unwrap();
    let directory = work("frame");
    let full = runtime(&owners(), Case::AfterComplete).unwrap();
    let text="@topal_x86_participant_slots_v1 = external global [73728 x i64]\ndeclare i64 @d.load(i64)\ndeclare i64 @d.read(i64)\n".to_owned()+&function(&full,"d.frame");
    fs::write(directory.join("frame.c"),r#"#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
uint64_t topal_x86_participant_slots_v1[73728] __attribute__((aligned(4096)));
extern _Bool frame(uint64_t,uint64_t,uint64_t) __asm__("d.frame");
uint64_t load(uint64_t) __asm__("d.load");
uint64_t read_word(uint64_t) __asm__("d.read");
static uint64_t ready,allowed;static unsigned reads,cases;
uint64_t load(uint64_t index){if(index!=4){_Exit(5);}return ready;}
uint64_t read_word(uint64_t address){if(address!=allowed){_Exit(6);}reads++;return *(uint64_t *)(uintptr_t)address;}
int main(void){
 uintptr_t base=(uintptr_t)topal_x86_participant_slots_v1;
 for(unsigned slot=0;slot<2;slot++)for(unsigned vector=0;vector<256;vector++){
  uintptr_t top=base+slot*36864+(vector==2?36864:vector==8?28672:32768);
  allowed=top-184;*(uint64_t *)(uintptr_t)allowed=vector;ready=3;
  if(!frame(slot,vector,allowed)||reads!=1){return 1;}reads=0;cases++;
  uint64_t bad[]={top-56,allowed-8,allowed+8,0,UINT64_MAX};
  for(unsigned i=0;i<5;i++){if(frame(slot,vector,bad[i])||reads){return 2;}cases++;}
  ready=0;if(frame(slot,vector,allowed)||reads){return 3;}cases++;
 }
 const uint64_t bad_slots[]={2,UINT64_MAX},bad_vectors[]={256,UINT64_MAX};
 for(unsigned i=0;i<2;i++){
  if(frame(bad_slots[i],6,allowed)||frame(0,bad_vectors[i],allowed)||reads){return 4;}cases+=2;
 }
 printf("{\"passed\":true,\"cases\":%u,\"assumed_route_readiness\":true,\"native_execution\":false}\n",cases);
 return 0;
}
"#).unwrap();
    let mut proof = serde_json::Value::Null;
    let mut rejected = 0;
    for (label, text, bad) in [
        ("actual", text.clone(), false),
        ("old-landing", text.replacen("%top,184", "%top,56", 1), true),
        (
            "wrong-retained",
            text.replacen("%top,184", "%top,192", 1),
            true,
        ),
    ] {
        let source = directory.join(format!("{label}.ll"));
        let object = directory.join(format!("{label}.o"));
        let executable = directory.join(label);
        fs::write(&source, text).unwrap();
        let output = Command::new(tools.tool_path("llc"))
            .args(["-filetype=obj", "-O2", "-mtriple=x86_64-unknown-linux-gnu"])
            .arg(source)
            .arg("-o")
            .arg(&object)
            .output()
            .unwrap();
        assert!(output.status.success());
        let output = Command::new("cc")
            .args([
                "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-fno-pie", "-no-pie",
            ])
            .arg(directory.join("frame.c"))
            .arg(object)
            .arg("-o")
            .arg(&executable)
            .output()
            .unwrap();
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        let output = Command::new(executable).output().unwrap();
        if bad {
            assert_eq!(output.status.code(), Some(1));
            rejected += 1;
        } else {
            assert!(output.status.success());
            proof = serde_json::from_slice(&output.stdout).unwrap();
            assert_eq!(proof["cases"], 3588);
        }
    }
    proof["executed_negative_controls"] = rejected.into();
    fs::write(
        directory.join("frame-proof.json"),
        serde_json::to_vec_pretty(&proof).unwrap(),
    )
    .unwrap();
    eprintln!("retained native frame: {}", directory.display());
}

#[test]
#[ignore = "four private retained-entry image constructions and three preceding images; no VM execution"]
fn retained_native_constructs_four_candidates_and_preserves_preceding_images() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    for case in Case::ALL {
        let build = super::super::native_tests::prepare_retained_native_fixture(case);
        eprintln!(
            "retained native build-only {}: {}",
            case as u8,
            build.display()
        );
    }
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
            let expected = &receipt["cases"][label]["artifacts"][name];
            assert_eq!(
                crate::artifact::sha256(&bytes),
                expected["sha256"].as_str().unwrap()
            );
            assert_eq!(bytes.len() as u64, expected["bytes"].as_u64().unwrap());
        }
        eprintln!("retained native preserved {label}: {}", build.display());
    }
}

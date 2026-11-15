//! Closed publication probes and ordinary host predicates; no native qualification.
use super::*;
use std::{fs,path::{Path,PathBuf},process::Command};
fn owners() -> Owners {
    use crate::{systems_frame_ownership::Purpose as P,systems_user_extent::Owner};
    let values=[(5,1,P::BootstrapHierarchy),(5,1,P::StaticImageHierarchy),(1,1,P::StaticImageLeaf),
        (503,1,P::StaticImagePayload),(2,2,P::StaticImageStack)].into_iter().enumerate().map(|(slot,(count,pins,purpose))|
        Owner {slot:slot as u64,count,alignment:1,pins,purpose}).collect::<Vec<_>>();
    Owners {root_object_sha256:"a".repeat(64),token_bytes:120,bootstrap:values[0],roles:values[1..].try_into().unwrap()}
}
fn work(label: &str) -> PathBuf {
    let nonce=std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
    let path=Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("../../linux-kernel/.cache/x86_64/record-reentry-{label}-{}-{nonce}",std::process::id()));
    fs::create_dir_all(path.parent().unwrap()).unwrap();fs::create_dir(&path).unwrap();path
}
#[test]
fn record_reentry_components_bind_three_distinct_stages_and_keep_closed_guards() {
    let tools=crate::LlvmTools::discover(None).unwrap();let work=work("component");let mut proofs=vec![];
    crate::systems_frame_publication::compile(ADAPTER,&adapter().unwrap(),&tools,&work).unwrap();
    let adapter_proof=inspect_adapter(&fs::read(work.join(format!("{ADAPTER}.o"))).unwrap(),
        &fs::read_to_string(work.join(format!("{ADAPTER}-disassembly.stdout.log"))).unwrap()).unwrap();
    for case in Case::ALL {
        let directory=work.join((case as u8).to_string());fs::create_dir(&directory).unwrap();
        let text=runtime(&owners(),case).unwrap();
        crate::systems_frame_publication::compile(ROLE,&text,&tools,&directory).unwrap();
        let bytes=fs::read(directory.join(format!("{ROLE}.o"))).unwrap();
        let dis=fs::read_to_string(directory.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
        let proof=inspect(&bytes,&dis).unwrap();assert_eq!(proof["record_reentry"],contract(case));
        assert!(super::super::terminal_reentry::inspect(&bytes,&dis).is_err());
        assert!(super::super::returned_native::inspect(&bytes,&dis).is_err());
        assert!(super::super::returned_terminal::inspect(&bytes,&dis).is_err());
        assert_eq!(proof["returned_view"]["record_lookup"],false);
        assert_eq!(proof["phase_selection"]["returned_terminal_admission"],false);
        assert_eq!(proof["predicate_shared_memory_access"],false);
        assert!(proof["conservative_stack_bytes"].as_u64().unwrap()+adapter_proof["adapter_stack_bytes"].as_u64().unwrap()<=4096);
        for (label,from,to) in [
            ("extra-fault","\"ud2\"","\"ud2; ud2\""),
            ("shared-probe-store","  call void asm sideeffect \"ud2\"","  store volatile i64 1,ptr @topal_x86_returned_phase_storage_v1,align 8\n  call void asm sideeffect \"ud2\"")
        ] {
            assert_eq!(text.matches(from).count(),1);let role=format!("record-reentry-bad-{label}");
            crate::systems_frame_publication::compile(&role,&text.replacen(from,to,1),&tools,&directory).unwrap();
            assert!(inspect(&fs::read(directory.join(format!("{role}.o"))).unwrap(),
                &fs::read_to_string(directory.join(format!("{role}-disassembly.stdout.log"))).unwrap()).is_err());
        }
        let header=format!("define internal void @{}(i64 %stage,i64 %slot) nounwind noinline noredzone noimplicitfloat {{\n",case.helper());
        assert_eq!(text.matches(&header).count(),1);
        for (label,body) in [
            ("shared-selector-store","  store volatile i64 1,ptr @topal_x86_returned_phase_storage_v1,align 8\n"),
            ("argument-selector-store","  %foreign = inttoptr i64 %slot to ptr\n  store volatile i64 1,ptr %foreign,align 8\n")
        ] {
            let role=format!("record-reentry-bad-{label}");
            crate::systems_frame_publication::compile(&role,&text.replacen(&header,&(header.clone()+body),1),&tools,&directory).unwrap();
            assert!(inspect(&fs::read(directory.join(format!("{role}.o"))).unwrap(),
                &fs::read_to_string(directory.join(format!("{role}-disassembly.stdout.log"))).unwrap()).is_err());
        }
        proofs.push(proof);
    }
    fs::write(work.join("component-proof.json"),serde_json::to_vec_pretty(&serde_json::json!({
        "cases":proofs,"adapter":adapter_proof,"compiled_negative_controls":12,"new_vm_runs":0,"native_qualified":false})).unwrap()).unwrap();
    eprintln!("record reentry component: {}",work.display());
}
#[test]
fn record_reentry_actual_gate_bodies_select_only_their_stage_and_peer_arguments() {
    let tools=crate::LlvmTools::discover(None).unwrap();let work=work("predicate");let mut controls=0;
    for case in Case::ALL {
        let full=runtime(&owners(),case).unwrap();
        for (gate,name,selected) in [("record",case.helper(),if case==Case::BeforeAck {None} else {Some(case as u8)}),
            ("observer",OBSERVE,if case==Case::BeforeAck {Some(2)} else {None})] {
            let header=if gate=="record" {format!("define internal void @{name}(")} else {format!("define void @{name}(")};
            let start=full.find(&header).unwrap();let end=start+full[start..].find("\n}\n").unwrap()+3;
            let text=format!("declare void @{PROBE}() noreturn\n{}\n",full[start..end].replacen("define internal void","define void",1));
            let prefix=format!("{}-{gate}",case as u8);let source=work.join(format!("{prefix}.c"));
            let expected=selected.map_or("0".to_owned(),|kind|format!("kind=={kind} && slot==1"));
            fs::write(&source,format!(r#"#include <stdint.h>
#include <stdlib.h>
extern void gate(uint64_t,uint64_t) __asm__("{name}");
static int expected;
void probe(void) __asm__("{PROBE}") __attribute__((noreturn));
void probe(void) {{ _Exit(expected ? 0 : 1); }}
int main(int argc,char **argv) {{
 if(argc!=3)return 2;
 uint64_t kind=strtoull(argv[1],0,10),slot=strtoull(argv[2],0,10);
 expected={expected}; gate(kind,slot); return expected ? 1 : 0;
}}
"#)).unwrap();
            let mut variants=vec![("actual",text.clone(),false)];
            if let Some(value)=selected {
                let argument=if gate=="record" {"stage"} else {"kind"};
                let from=format!("%{argument},{value}");assert_eq!(text.matches(&from).count(),1);
                variants.push(("wrong-stage",text.replacen(&from,&format!("%{argument},{}",value+1),1),true));
                variants.push(("wrong-peer",text.replacen("%slot,1","%slot,0",1),true));
            }
            for (label,text,bad) in variants {
                let input=work.join(format!("{prefix}-{label}.ll"));let object=input.with_extension("o");let exe=work.join(format!("{prefix}-{label}"));
                fs::write(&input,text).unwrap();
                for mut command in [
                    {let mut c=Command::new(tools.tool_path("llc"));c.args(["-filetype=obj","-O2","-mtriple=x86_64-unknown-linux-gnu"]).arg(input).arg("-o").arg(&object);c},
                    {let mut c=Command::new("cc");c.args(["-std=c11","-O2","-Wall","-Wextra","-Werror","-fno-pie","-no-pie"]).arg(&source).arg(object).arg("-o").arg(&exe);c}
                ] {let output=command.output().unwrap();assert!(output.status.success(),"{}",String::from_utf8_lossy(&output.stderr));}
                let mut failed=0;
                for kind in 0..6 {for slot in [0,1,2,u64::MAX] {
                    if !Command::new(&exe).arg(kind.to_string()).arg(slot.to_string()).status().unwrap().success() {failed+=1;}
                }}
                assert_eq!(failed>0,bad);if bad {controls+=1;}
            }
        }
    }
    assert_eq!(controls,6);
    fs::write(work.join("predicate-proof.json"),b"{\"passed\":true,\"assumed_admitted_arguments\":true,\"cases\":144,\"executed_negative_controls\":6,\"test_only_linkage_export\":true,\"new_vm_runs\":0,\"native_kernel_qualification\":false}\n").unwrap();
    eprintln!("record reentry predicate: {}",work.display());
}

#[test]
#[ignore="bounded three-case construction and post-ack predecessor preservation; no VM execution"]
fn record_reentry_constructs_three_candidates_and_preserves_post_ack_image() {
    for case in Case::ALL {
        let build=super::super::native_tests::prepare_record_reentry_fixture(case);
        eprintln!("record reentry build-only {}: {}",case as u8,build.display());
    }
    let old=super::super::native_tests::prepare_terminal_reentry_fixture();
    let root=Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let receipt:serde_json::Value=serde_json::from_slice(&fs::read(root.join("linux-kernel/tools/user-memory/results/stage-4-terminal-reentry.json")).unwrap()).unwrap();
    for name in ["kernel.elf","bzImage"] {
        let bytes=fs::read(old.join(name)).unwrap();let fact=&receipt["artifacts"][name];
        assert_eq!(crate::artifact::sha256(&bytes),fact["sha256"].as_str().unwrap());
        assert_eq!(bytes.len() as u64,fact["bytes"].as_u64().unwrap());
    }
    eprintln!("record reentry preserved post-ack: {}",old.display());
}

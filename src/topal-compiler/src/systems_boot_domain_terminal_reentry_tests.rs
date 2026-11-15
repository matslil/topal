//! Explicit diagnostic predicates; host checks do not establish kernel context.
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
    let path=Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("../../linux-kernel/.cache/x86_64/terminal-reentry-{label}-{}-{nonce}",std::process::id()));
    fs::create_dir_all(path.parent().unwrap()).unwrap();fs::create_dir(&path).unwrap();path
}
#[test]
fn terminal_reentry_component_keeps_closed_guards_and_exact_reference_free_probe() {
    let tools=crate::LlvmTools::discover(None).unwrap();let work=work("component");let text=runtime(&owners()).unwrap();
    crate::systems_frame_publication::compile(ROLE,&text,&tools,&work).unwrap();
    let bytes=fs::read(work.join(format!("{ROLE}.o"))).unwrap();
    let dis=fs::read_to_string(work.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    let proof=inspect(&bytes,&dis).unwrap();
    assert!(super::super::returned_terminal::inspect(&bytes,&dis).is_err());
    assert!(super::super::returned_native::inspect(&bytes,&dis).is_err());
    assert_eq!(proof["returned_view"]["record_lookup"],false);
    assert_eq!(proof["phase_selection"]["returned_terminal_admission"],false);
    assert_eq!(proof["terminal_reentry"]["shared_probe_effects"],false);
    crate::systems_frame_publication::compile(ADAPTER,&adapter().unwrap(),&tools,&work).unwrap();
    let a=inspect_adapter(&fs::read(work.join(format!("{ADAPTER}.o"))).unwrap(),
        &fs::read_to_string(work.join(format!("{ADAPTER}-disassembly.stdout.log"))).unwrap()).unwrap();
    let bound=proof["conservative_stack_bytes"].as_u64().unwrap()+a["adapter_stack_bytes"].as_u64().unwrap();
    assert!(bound<=4096);
    for (name,from,to) in [
        ("extra-fault","\"ud2\"","\"ud2; ud2\""),
        ("shared-store","  call void asm sideeffect \"ud2\"","  store volatile i64 1,ptr @topal_x86_returned_phase_storage_v1,align 8\n  call void asm sideeffect \"ud2\"")
    ] {
        assert_eq!(text.matches(from).count(),1);
        let role=format!("reentry-bad-{name}");
        crate::systems_frame_publication::compile(&role,&text.replacen(from,to,1),&tools,&work).unwrap();
        assert!(inspect(&fs::read(work.join(format!("{role}.o"))).unwrap(),
            &fs::read_to_string(work.join(format!("{role}-disassembly.stdout.log"))).unwrap()).is_err());
    }
    fs::write(work.join("component-proof.json"),serde_json::to_vec_pretty(&serde_json::json!({
        "runtime":proof,"adapter":a,"combined_stack_bytes":bound,"compiled_controls":2,"new_vm_runs":0})).unwrap()).unwrap();
    eprintln!("terminal reentry component: {}",work.display());
}

#[test]
fn terminal_reentry_actual_observer_branch_selects_only_the_peer_post_ack_arguments() {
    let tools=crate::LlvmTools::discover(None).unwrap();let work=work("predicate");let full=runtime(&owners()).unwrap();
    let start=full.find(&format!("define void @{OBSERVE}(")).unwrap();
    let end=start+full[start..].find("\n}\n").unwrap()+3;
    let text=format!("declare void @{PROBE}() noreturn\n{}\n",&full[start..end]);
    let c=format!(r#"#include <stdint.h>
#include <stdlib.h>
extern void {OBSERVE}(uint64_t,uint64_t);
static int expected;
void probe(void) __asm__("{PROBE}") __attribute__((noreturn));
void probe(void) {{ _Exit(expected ? 0 : 1); }}
int main(int argc,char **argv) {{
 if(argc!=3)return 2;
 uint64_t kind=strtoull(argv[1],0,10),slot=strtoull(argv[2],0,10);
 expected=kind==3 && slot==1;
 {OBSERVE}(kind,slot);
 return expected ? 1 : 0;
}}
"#);
    fs::write(work.join("predicate.c"),c).unwrap();
    for (label,source,bad) in [("predicate",text.clone(),false),
        ("wrong-kind",text.replacen("%kind,3","%kind,2",1),true),
        ("wrong-member",text.replacen("%slot,1","%slot,0",1),true)] {
        let input=work.join(format!("{label}.ll"));let object=work.join(format!("{label}.o"));let exe=work.join(label);
        fs::write(&input,source).unwrap();
        for mut command in [
            {let mut c=Command::new(tools.tool_path("llc"));c.args(["-filetype=obj","-O2","-mtriple=x86_64-unknown-linux-gnu"]).arg(input).arg("-o").arg(&object);c},
            {let mut c=Command::new("cc");c.args(["-std=c11","-O2","-Wall","-Wextra","-Werror","-fno-pie","-no-pie"]).arg(work.join("predicate.c")).arg(object).arg("-o").arg(&exe);c}
        ] {let output=command.output().unwrap();assert!(output.status.success(),"{}",String::from_utf8_lossy(&output.stderr));}
        let mut failures=0;
        for kind in 0..6 {for slot in [0,1,2,u64::MAX] {
            if !Command::new(&exe).arg(kind.to_string()).arg(slot.to_string()).status().unwrap().success() {failures+=1;}
        }}
        assert_eq!(failures>0,bad);
    }
    fs::write(work.join("predicate-proof.json"),b"{\"passed\":true,\"assumed_admitted_arguments\":true,\"cases\":24,\"executed_negative_controls\":2,\"new_vm_runs\":0,\"native_kernel_qualification\":false}\n").unwrap();
    eprintln!("terminal reentry predicate: {}",work.display());
}

#[test]
#[ignore="bounded full construction and preservation; no VM execution"]
fn terminal_reentry_constructs_candidate_and_preserves_returned_image() {
    let build=super::super::native_tests::prepare_terminal_reentry_fixture();
    eprintln!("terminal reentry build-only: {}",build.display());
    let old=super::super::native_tests::prepare_returned_native_fixture(super::super::returned_native::Case::Returned);
    let root=Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let receipt:serde_json::Value=serde_json::from_slice(&fs::read(root.join("linux-kernel/tools/user-memory/results/stage-4-returned-native.json")).unwrap()).unwrap();
    for name in ["kernel.elf","bzImage"] {
        let bytes=fs::read(old.join(name)).unwrap();let fact=&receipt["cases"]["returned"]["artifacts"][name];
        assert_eq!(crate::artifact::sha256(&bytes),fact["sha256"].as_str().unwrap());
        assert_eq!(bytes.len() as u64,fact["bytes"].as_u64().unwrap());
    }
    eprintln!("terminal reentry preserved returned: {}",old.display());
}

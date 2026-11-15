//! Component and compiled snapshot evidence; never actual exception admission.
use super::*;
use std::{fs,path::{Path,PathBuf},process::Command};

fn work(label: &str) -> PathBuf {
    let nonce=std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
    let path=Path::new(env!("CARGO_MANIFEST_DIR")).join(format!(
        "../../linux-kernel/.cache/x86_64/returned-view-unit-{label}-{}-{nonce}",std::process::id()));
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    fs::create_dir(&path).unwrap();
    path
}

fn function(text: &str,name: &str) -> String {
    let start=text.lines().find(|line|line.starts_with("define ") && line.contains(&format!("@{name}("))).unwrap();
    let at=text.find(start).unwrap();
    let end=at+text[at..].find("\n}\n").unwrap()+3;
    text[at..end].to_owned()+"\n"
}

fn owners() -> Owners {
    use crate::{systems_frame_ownership::Purpose as P,systems_user_extent::Owner};
    let values=[(5,1,P::BootstrapHierarchy),(5,1,P::StaticImageHierarchy),
        (1,1,P::StaticImageLeaf),(503,1,P::StaticImagePayload),(2,2,P::StaticImageStack)]
        .into_iter().enumerate().map(|(slot,(count,pins,purpose))| Owner {
            slot:slot as u64,count,alignment:1,pins,purpose}).collect::<Vec<_>>();
    Owners {root_object_sha256:"a".repeat(64),token_bytes:120,bootstrap:values[0],
        roles:values[1..].try_into().unwrap()}
}

#[test]
fn returned_view_rejects_invalid_descriptions_before_binding_arithmetic() {
    let baseline=owners();
    let mut cases=vec![baseline.clone();6];
    cases[0].bootstrap.slot=u64::MAX;
    cases[1].bootstrap.count=u64::MAX;
    cases[2].token_bytes=0;
    cases[3].root_object_sha256="unknown".into();
    cases[4].roles[0].slot=baseline.bootstrap.slot;
    cases[5].roles[3].pins=1;
    for invalid in cases {assert!(runtime(&invalid).is_err());}
}

#[test]
fn returned_view_component_preserves_whole_owners_and_excludes_phase_effects() {
    let owners=owners();
    let text=runtime(&owners).unwrap();
    let tools=crate::LlvmTools::discover(None).unwrap();
    let work=work("component");
    crate::systems_frame_publication::compile(ROLE,&text,&tools,&work).unwrap();
    let bytes=fs::read(work.join(format!("{ROLE}.o"))).unwrap();
    let disassembly=fs::read_to_string(work.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    let proof=inspect(&bytes,&disassembly).unwrap();
    assert!(super::super::inspect_runtime(&bytes,&disassembly).is_err());
    assert!(super::super::inspect_syscall_runtime(&bytes,&disassembly).is_err());
    assert!(super::super::inspect_returned_writer_runtime(&bytes,&disassembly).is_err());
    assert!(proof["conservative_stack_bytes"].as_u64().unwrap()<=4096);
    assert_eq!(proof["returned_view"]["record_lookup"],false);
    let calls=proof["calls"].as_object().unwrap();
    assert_eq!(calls["e.snapshot"],serde_json::json!(["d.local"]));
    assert_eq!(calls["e.frame_snapshot"],serde_json::json!(["d.local"]));
    assert_eq!(calls["e.observe"],serde_json::json!([]));
    assert_eq!(calls["e.owners"],serde_json::json!(["d.apic","d.context_bindings","d.local",
        "d.local_put","d.owner","d.slot","v.require"]));
    // The generated whole-owner body is shared unchanged with ordinary writers.
    let binding=super::super::returned_writers::owner_bindings(&owners);
    assert_eq!(function(&text,"e.owners").matches(&binding).count(),1);
    assert_eq!(function(&text,"v.view").matches(&binding).count(),1);
    let entry=function(&text,ENTRY);
    let offsets=["call void @d.capture", "call i1 @e.snapshot", "label %retained_frame,label %bad",
        "retained_frame:", "call i64 @d.read", "call i1 @e.frame_snapshot",
        "label %validate_owners,label %bad", "validate_owners:", "call void @e.owners", "call void @v.tables"]
        .map(|token|entry.find(token).unwrap());
    assert!(offsets.windows(2).all(|pair|pair[0]<pair[1]));
    assert_eq!(entry.matches("call i64 @d.read").count(),1);
    assert!(entry.contains("icmp eq i64 %next,7"));
    assert!(!entry.contains("@v.word") && !entry.contains("@v.header"));
    // A reachable record read must be rejected even with a valid closed graph,
    // stack accounting and the same set of object functions/imports.
    let bad=text.replacen("  call void @e.observe(i64 3,i64 %root)",
        "  %illegal = call i64 @v.word(i64 21)\n  call void @e.observe(i64 3,i64 %illegal)",1);
    assert_ne!(bad,text);
    let bad_role="returned-view-forbidden-record";
    crate::systems_frame_publication::compile(bad_role,&bad,&tools,&work).unwrap();
    let bad_bytes=fs::read(work.join(format!("{bad_role}.o"))).unwrap();
    let bad_dis=fs::read_to_string(work.join(format!("{bad_role}-disassembly.stdout.log"))).unwrap();
    let error=inspect(&bad_bytes,&bad_dis).unwrap_err();
    assert!(error.to_string().contains("forbidden view effect v.word"));
    let bad=text.replacen("  call void @e.observe(i64 3,i64 %root)",
        "  %illegal_direct = load volatile i64,ptr @topal_x86_returned_phase_storage_v1,align 8\n  call void @e.observe(i64 3,i64 %illegal_direct)",1);
    let direct_role="returned-view-forbidden-direct-record";
    crate::systems_frame_publication::compile(direct_role,&bad,&tools,&work).unwrap();
    let bad_bytes=fs::read(work.join(format!("{direct_role}.o"))).unwrap();
    let bad_dis=fs::read_to_string(work.join(format!("{direct_role}-disassembly.stdout.log"))).unwrap();
    let error=inspect(&bad_bytes,&bad_dis).unwrap_err();
    assert!(error.to_string().contains("forbidden view reference topal_x86_returned_phase_storage_v1"));
    fs::write(work.join("component-proof.json"),serde_json::to_vec_pretty(&proof).unwrap()).unwrap();
    eprintln!("returned view component: {}",work.display());
}

// This test builds an ordinary host executable containing only the exact local
// snapshot predicates, their ordinary array reader and a first-party harness.
// It contains no privileged capture, owner lookup, guest or phase-record code.
#[test]
fn returned_view_compiled_snapshot_predicates_reject_each_foreign_control_and_frame() {
    let tools=crate::LlvmTools::discover(None).unwrap();
    let work=work("snapshots");
    let component=component().unwrap();
    let local=function(include_str!("runtime/kernel_boot_domain_context.ll"),"d.local");
    let mut text=format!("@topal_x86_participant_slots_v1 = global [73728 x i64] zeroinitializer,align 4096\ndefine void @{}() {{ ret void }}\n",
        super::super::entry_anchor::FAULT);
    text+=&local;
    text+=&function(&component,"e.snapshot");
    text+=&function(&component,"e.frame_snapshot");
    let slot="ptrtoint (ptr @topal_x86_participant_slots_v1 to i64)";
    // Independent observed ABI baseline: these are fixture values, not a loop
    // over the production predicate's expected-value table.
    let controls:Vec<String>=vec!["2147549201".into(),"2097152".into(),"32".into(),"3328".into(),
        format!("add (i64 {slot},i64 12288)"),format!("add (i64 {slot},i64 20480)"),
        "48".into(),"63".into(),"4095".into(),"16".into(),"0".into(),"2".into()];
    let (_,end)=super::super::super::image_contract::bootstrap_stack_range();
    let frame=vec!["6".into(),"0".into(),format!("ptrtoint (ptr @{} to i64)",super::super::entry_anchor::FAULT),
        "16".into(),"2".into(),end.to_string(),"24".into()];
    let want_frame=format!("add (i64 {slot},i64 32712)");
    text+="define void @_start() noreturn {\n  %context = alloca [13 x i64],align 16\n  %words = alloca [7 x i64],align 16\n";
    for (base,values) in [("context",&controls),("words",&frame)] {
        for (i,value) in values.iter().enumerate() {
            text+=&format!("  %{base}{i} = getelementptr i64,ptr %{base},i64 {i}\n  store volatile i64 {value},ptr %{base}{i},align 8\n");
        }
    }
    let mut count=0;
    let mut verdict=|text: &mut String,call: String,expected: bool| {
        let n=count;count+=1;
        *text+=&format!("  %r{n} = {call}\n  %v{n} = icmp eq i1 %r{n},{expected}\n");
        let prior=if n==0 {"true".into()} else {format!("%good{}",n-1)};
        *text+=&format!("  %good{n} = and i1 {prior},%v{n}\n");
    };
    let scalar=|vector: &str,at: &str,root: &str| format!("call i1 @e.snapshot(i64 {vector},i64 {at},i64 {root},ptr %context)");
    let framed="call i1 @e.frame_snapshot(ptr %words)".to_owned();
    verdict(&mut text,scalar("6",&want_frame,"2097152"),true);
    verdict(&mut text,framed.clone(),true);
    for (base,values) in [("context",&controls),("words",&frame)] {
        for (i,value) in values.iter().enumerate() {
            let bit=if (base=="context" && i==11) || (base=="words" && i==4) {256} else {1};
            text+=&format!("  %alter_{base}{i} = xor i64 {value},{bit}\n  store volatile i64 %alter_{base}{i},ptr %{base}{i},align 8\n");
            verdict(&mut text,if base=="context" {scalar("6",&want_frame,"2097152")} else {framed.clone()},false);
            text+=&format!("  store volatile i64 {value},ptr %{base}{i},align 8\n");
        }
    }
    for bit in [512,1024] {
        for (base,index,call) in [("context",11,scalar("6",&want_frame,"2097152")),("words",4,framed.clone())] {
            text+=&format!("  store volatile i64 {},ptr %{base}{index},align 8\n",2|bit);
            verdict(&mut text,call,false);
            text+=&format!("  store volatile i64 2,ptr %{base}{index},align 8\n");
        }
    }
    for call in [scalar("14",&want_frame,"2097152"),scalar("6",&want_frame,"2097153"),
        scalar("6",&want_frame,"0"),scalar("6",&format!("add (i64 {slot},i64 32720)"),"2097152"),
        scalar("6",&format!("add (i64 {slot},i64 32704)"),"2097152")] {verdict(&mut text,call,false);}
    // Ordinary arithmetic flags may vary; IF/TF/DF remain forbidden.
    for (base,index,call) in [("context",11,scalar("6",&want_frame,"2097152")),("words",4,framed)] {
        text+=&format!("  store volatile i64 67,ptr %{base}{index},align 8\n");
        verdict(&mut text,call,true);
    }
    text+=&format!("  %failed = xor i1 %good{},true\n  %status = zext i1 %failed to i64\n  call void asm sideeffect \"syscall\",\"{{rax}},{{rdi}},~{{rcx}},~{{r11}},~{{memory}}\"(i64 60,i64 %status)\n  unreachable\n}}\n",count-1);
    let input=work.join("snapshots.ll");fs::write(&input,&text).unwrap();
    let object=work.join("snapshots.o");
    for mut command in [
        {let mut c=Command::new(tools.tool_path("llc"));c.args(["-filetype=obj","-O2","-mtriple=x86_64-unknown-linux-gnu","--frame-pointer=all"])
            .arg(&input).arg("-o").arg(&object);c},
        {let mut c=Command::new(tools.tool_path("rust-lld"));c.args(["-flavor","gnu","-static","--no-dynamic-linker","-e","_start"])
            .arg(&object).arg("-o").arg(work.join("snapshots"));c},
    ] {
        let output=command.output().unwrap();
        assert!(output.status.success(),"{command:?}: {}",String::from_utf8_lossy(&output.stderr));
    }
    let output=Command::new(work.join("snapshots")).output().unwrap();
    assert!(output.status.success(),"snapshot predicates failed: {:?}",output.status);
    fs::write(work.join("snapshot-proof.json"),serde_json::to_vec_pretty(&serde_json::json!({
        "passed":true,"snapshot_verdicts":count,"new_vm_runs":0,"actual_exception_execution":false,
        "source_sha256":crate::artifact::sha256(text.as_bytes()),
        "executable_sha256":crate::artifact::sha256(&fs::read(work.join("snapshots")).unwrap())})).unwrap()).unwrap();
    eprintln!("returned view snapshots: {}",work.display());
}

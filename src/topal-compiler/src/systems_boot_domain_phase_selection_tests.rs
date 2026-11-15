//! Component evidence; assumptions in isolated host tests grant no kernel view.
use super::*;
use std::{fs,path::{Path,PathBuf},process::Command};

fn owners() -> Owners {
    use crate::{systems_frame_ownership::Purpose as P,systems_user_extent::Owner};
    let values=[(5,1,P::BootstrapHierarchy),(5,1,P::StaticImageHierarchy),
        (1,1,P::StaticImageLeaf),(503,1,P::StaticImagePayload),(2,2,P::StaticImageStack)]
        .into_iter().enumerate().map(|(slot,(count,pins,purpose))|Owner {
            slot:slot as u64,count,alignment:1,pins,purpose}).collect::<Vec<_>>();
    Owners {root_object_sha256:"a".repeat(64),token_bytes:120,bootstrap:values[0],roles:values[1..].try_into().unwrap()}
}
fn work(label: &str) -> PathBuf {
    let nonce=std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
    let path=Path::new(env!("CARGO_MANIFEST_DIR")).join(format!(
        "../../linux-kernel/.cache/x86_64/phase-selection-{label}-{}-{nonce}",std::process::id()));
    fs::create_dir_all(path.parent().unwrap()).unwrap();fs::create_dir(&path).unwrap();path
}
fn function(text: &str,name: &str) -> String {
    let header=text.lines().find(|s|s.starts_with("define ") && s.contains(&format!("@{name}("))).unwrap();
    let start=text.find(header).unwrap();let end=start+text[start..].find("\n}\n").unwrap()+3;
    text[start..end].to_owned()+"\n"
}

#[test]
fn phase_selection_is_closed_one_shot_and_preserves_view_nonauthority() {
    let tools=crate::LlvmTools::discover(None).unwrap();let work=work("component");
    let text=runtime(&owners()).unwrap();
    crate::systems_frame_publication::compile(ROLE,&text,&tools,&work).unwrap();
    let bytes=fs::read(work.join(format!("{ROLE}.o"))).unwrap();
    let dis=fs::read_to_string(work.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    let proof=inspect(&bytes,&dis).unwrap();
    assert!(super::super::returned_view::inspect(&bytes,&dis).is_err());
    assert!(proof["conservative_stack_bytes"].as_u64().unwrap()<=4096);
    assert_eq!(proof["returned_view"]["record_lookup"],false);
    assert_eq!(proof["phase_selection"]["phase_consumption"],true);
    assert_eq!(proof["phase_selection"]["returned_terminal_admission"],false);
    let consumer=function(&text,ENTRY);
    assert!(consumer.find(&format!("call i1 @{}",super::super::returned_view::ENTRY)).unwrap()
        <consumer.find("call i1 @r.bindings").unwrap());
    assert_eq!(consumer.matches("cmpxchg").count(),1);
    assert!(consumer.contains("i64 4,i64 6 acq_rel acquire"));
    for (label,insert,message) in [
        ("terminal-call","  %illegal_terminal = call i64 @d.poison(i64 0,i64 31101)\n","forbidden selection effect d.poison"),
        ("direct-publication","  store volatile i64 1,ptr getelementptr ([256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 7),align 8\n","forbidden consumer reference topal_x86_boot_domain_failure_v1")
    ] {
        let altered=text.replacen("  call void @r.observe(i64 2,i64 %root,i64 6)",&format!("{insert}  call void @r.observe(i64 2,i64 %root,i64 6)"),1);
        let role=format!("phase-selection-bad-{label}");
        crate::systems_frame_publication::compile(&role,&altered,&tools,&work).unwrap();
        let bytes=fs::read(work.join(format!("{role}.o"))).unwrap();
        let dis=fs::read_to_string(work.join(format!("{role}-disassembly.stdout.log"))).unwrap();
        assert!(inspect(&bytes,&dis).unwrap_err().to_string().contains(message));
    }
    fs::write(work.join("component-proof.json"),serde_json::to_vec_pretty(&proof).unwrap()).unwrap();
    eprintln!("phase selection component: {}",work.display());
}

#[test]
fn phase_selection_adapter_has_two_attempts_and_keeps_old_inspector_refusal() {
    let layout=super::super::returned_resource::tests::test_layout();
    let old=crate::systems_image_backing::Plan::for_normalized_view(&layout).unwrap();
    let plan=crate::systems_image_backing::Plan::for_phase_selection(&layout).unwrap();
    assert!(!old.has_phase_selection());assert!(plan.has_phase_selection() && plan.has_normalized_view());
    assert_eq!(super::super::entry_anchor::constructor(&old).unwrap(),super::super::entry_anchor::constructor(&plan).unwrap());
    let text=adapter().unwrap();let entry=function(&text,super::super::entry_anchor::ENTRY);
    assert_eq!(entry.matches(&format!("call i1 @{ENTRY}")).count(),2);
    assert!(!entry.contains("br i1"));
    let tools=crate::LlvmTools::discover(None).unwrap();let work=work("adapter");
    crate::systems_frame_publication::compile(ADAPTER,&text,&tools,&work).unwrap();
    let bytes=fs::read(work.join(format!("{ADAPTER}.o"))).unwrap();
    let dis=fs::read_to_string(work.join(format!("{ADAPTER}-disassembly.stdout.log"))).unwrap();
    assert!(super::super::normalized_view::inspect(&bytes,&dis).is_err());
    assert!(super::super::entry_anchor::inspect(&bytes,&dis).is_err());
    let proof=inspect_adapter(&bytes,&dis).unwrap();
    assert_eq!(proof["record_lookup"],true);
    assert!(proof["adapter_stack_bytes"].as_u64().unwrap()<256);
}

#[test]
fn phase_selection_actual_cas_rejects_repeat_expiry_and_unknown_view_under_assumptions() {
    let tools=crate::LlvmTools::discover(None).unwrap();let work=work("atomic");
    let body=include_str!("runtime/kernel_boot_domain_phase_selection.ll");
    let mut text="@topal_x86_returned_phase_storage_v1 = global [32 x i64] zeroinitializer,align 64\n@view = global i1 true\n@lookups = global i64 0\n".to_owned();
    text+=&format!("define i1 @{}(i64 %v,i64 %f,i64 %r) noinline {{\n  %ok = load volatile i1,ptr @view\n  ret i1 %ok\n}}\n",super::super::returned_view::ENTRY);
    text+="define internal i1 @r.bindings(i64 %r,i64 %f) noinline {\n  %n = load volatile i64,ptr @lookups\n  %next = add i64 %n,1\n  store volatile i64 %next,ptr @lookups\n  %word = load atomic i64,ptr getelementptr ([32 x i64],ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 21) acquire,align 8\n  %ok = icmp eq i64 %word,4\n  ret i1 %ok\n}\n";
    text+=&function(body,"r.observe");text+=&function(body,ENTRY);
    text+=&format!(r#"
define void @_start() noreturn {{
  %phase = getelementptr [32 x i64],ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 21
  store atomic i64 4,ptr %phase release,align 8
  %first = call i1 @{ENTRY}(i64 6,i64 0,i64 0)
  %repeat = call i1 @{ENTRY}(i64 6,i64 0,i64 0)
  %selected = load atomic i64,ptr %phase acquire,align 8
  %six = icmp eq i64 %selected,6
  %no_repeat = xor i1 %repeat,true
  %a = and i1 %first,%no_repeat
  %b = and i1 %a,%six
  store atomic i64 5,ptr %phase release,align 8
  %expired = call i1 @{ENTRY}(i64 6,i64 0,i64 0)
  %still_expired = load atomic i64,ptr %phase acquire,align 8
  %five = icmp eq i64 %still_expired,5
  %no_expired = xor i1 %expired,true
  %c = and i1 %five,%no_expired
  store volatile i1 false,ptr @view
  store volatile i64 0,ptr @lookups
  store atomic i64 4,ptr %phase release,align 8
  %unknown = call i1 @{ENTRY}(i64 6,i64 0,i64 0)
  %no_unknown = xor i1 %unknown,true
  %count = load volatile i64,ptr @lookups
  %untouched = icmp eq i64 %count,0
  %candidate = load atomic i64,ptr %phase acquire,align 8
  %four = icmp eq i64 %candidate,4
  %d = and i1 %no_unknown,%untouched
  %e = and i1 %d,%four
  %bc = and i1 %b,%c
  %all = and i1 %bc,%e
  %bad = xor i1 %all,true
  %status = zext i1 %bad to i64
  call void asm sideeffect "syscall","{{rax}},{{rdi}},~{{rcx}},~{{r11}},~{{memory}}"(i64 60,i64 %status)
  unreachable
}}
"#);
    let input=work.join("atomic.ll");fs::write(&input,&text).unwrap();let object=work.join("atomic.o");
    for mut cmd in [
        {let mut c=Command::new(tools.tool_path("llc"));c.args(["-filetype=obj","-O2","-mtriple=x86_64-unknown-linux-gnu"]).arg(&input).arg("-o").arg(&object);c},
        {let mut c=Command::new(tools.tool_path("rust-lld"));c.args(["-flavor","gnu","-static","--no-dynamic-linker","-e","_start"]).arg(&object).arg("-o").arg(work.join("atomic"));c}
    ] {
        let output=cmd.output().unwrap();assert!(output.status.success(),"{cmd:?}: {}",String::from_utf8_lossy(&output.stderr));
    }
    assert!(Command::new(work.join("atomic")).status().unwrap().success());
    fs::write(work.join("atomic-proof.json"),serde_json::to_vec_pretty(&serde_json::json!({
        "passed":true,"new_vm_runs":0,"assumes_view_and_producer_bindings":true,
        "native_kernel_qualification":false,"source_sha256":crate::artifact::sha256(text.as_bytes()),
        "executable_sha256":crate::artifact::sha256(&fs::read(work.join("atomic")).unwrap())})).unwrap()).unwrap();
    eprintln!("phase selection atomic model: {}",work.display());
}

#[test]
#[ignore = "requires bounded full reconstruction; zero VM launches"]
fn phase_selection_constructs_and_preserves_preceding_view_image() {
    let build=super::super::native_tests::prepare_phase_selection_fixture();
    let c:serde_json::Value=serde_json::from_slice(&fs::read(build.join("boot-domain-contract.json")).unwrap()).unwrap();
    assert_eq!(c["schema"],"topal.boot-domain.phase-selection-fixture.x86_64/1");
    assert_eq!(c["phase_selection"],contract());
    assert!(c["entry_anchor"]["combined_runtime_stack_bytes"].as_u64().unwrap()<=4096);
    eprintln!("phase selection build-only: {}",build.display());
    let prior=super::super::native_tests::prepare_normalized_view_fixture();
    let repo=Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let reference:serde_json::Value=serde_json::from_slice(&fs::read(repo.join(
        "linux-kernel/tools/user-memory/results/stage-4-normalized-view-native.json")).unwrap()).unwrap();
    for name in ["kernel.elf","bzImage"] {
        let bytes=fs::read(prior.join(name)).unwrap();
        assert_eq!(crate::artifact::sha256(&bytes),reference["artifacts"][name]["sha256"].as_str().unwrap());
        assert_eq!(bytes.len() as u64,reference["artifacts"][name]["bytes"].as_u64().unwrap());
    }
    eprintln!("phase selection unchanged view: {}",prior.display());
}

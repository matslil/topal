//! Assumption-based host execution is not privileged/native admission evidence.
use super::*;
use std::{fs, path::{Path, PathBuf}, process::Command};

fn owners() -> Owners {
    use crate::{systems_frame_ownership::Purpose as P, systems_user_extent::Owner};
    let values = [(5,1,P::BootstrapHierarchy),(5,1,P::StaticImageHierarchy),
        (1,1,P::StaticImageLeaf),(503,1,P::StaticImagePayload),(2,2,P::StaticImageStack)]
        .into_iter().enumerate().map(|(slot,(count,pins,purpose))| Owner {
            slot:slot as u64,count,alignment:1,pins,purpose}).collect::<Vec<_>>();
    Owners {root_object_sha256:"a".repeat(64),token_bytes:120,bootstrap:values[0],roles:values[1..].try_into().unwrap()}
}
fn work(label: &str) -> PathBuf {
    let nonce = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos();
    let path = Path::new(env!("CARGO_MANIFEST_DIR")).join(format!(
        "../../linux-kernel/.cache/x86_64/returned-terminal-{label}-{}-{nonce}",std::process::id()));
    fs::create_dir_all(path.parent().unwrap()).unwrap(); fs::create_dir(&path).unwrap(); path
}
fn function(text: &str, name: &str) -> String {
    let header = text.lines().find(|line| line.starts_with("define ") && line.contains(&format!("@{name}("))).unwrap();
    let start = text.find(header).unwrap(); let end = start + text[start..].find("\n}\n").unwrap() + 3;
    text[start..end].to_owned() + "\n"
}
fn compile(role: &str, text: &str, tools: &crate::LlvmTools, work: &Path) -> (Vec<u8>, String) {
    crate::systems_frame_publication::compile(role,text,tools,work).unwrap();
    (fs::read(work.join(format!("{role}.o"))).unwrap(),
     fs::read_to_string(work.join(format!("{role}-disassembly.stdout.log"))).unwrap())
}

fn references(file: &object::File<'_>, section: &object::Section<'_, '_>) -> Vec<String> {
    section.relocations().map(|(offset,r)| {
        let RelocationTarget::Symbol(index) = r.target() else {panic!("non-symbol reference")};
        let target = file.symbol_by_index(index).unwrap();
        let name = if target.kind() == SymbolKind::Section {
            file.section_by_index(target.section_index().unwrap()).unwrap().name().unwrap().to_owned()
        } else {target.name().unwrap().to_owned()};
        format!("{offset}:{name}:{}:{:?}",r.addend(),r.flags())
    }).collect()
}

#[test]
fn returned_terminal_component_keeps_preceding_closures_bytes_and_stack_limit() {
    let tools = crate::LlvmTools::discover(None).unwrap(); let work = work("component");
    let original = super::super::phase_selection::runtime(&owners()).unwrap();
    let text = runtime(&owners()).unwrap(); assert!(text.starts_with(&original));
    let (old, old_dis) = compile(super::super::phase_selection::ROLE,&original,&tools,&work);
    let (bytes, dis) = compile(ROLE,&text,&tools,&work);
    let old_proof = super::super::phase_selection::inspect(&old,&old_dis).unwrap();
    let proof = inspect(&bytes,&dis).unwrap();
    let previous = object::File::parse(old.as_slice()).unwrap();
    let current = object::File::parse(bytes.as_slice()).unwrap();
    let mut preserved = Vec::new();
    for symbol in previous.symbols().filter(|s| s.is_definition() && s.kind() == SymbolKind::Text) {
        let name = symbol.name().unwrap(); let now = current.symbol_by_name(name).unwrap();
        let before = previous.section_by_index(symbol.section_index().unwrap()).unwrap();
        let after = current.section_by_index(now.section_index().unwrap()).unwrap();
        assert_eq!(before.data().unwrap(),after.data().unwrap(),"preceding machine code changed: {name}");
        assert_eq!(references(&previous,&before),references(&current,&after),"preceding references changed: {name}");
        assert_eq!(old_proof["calls"][name],proof["calls"][name]);
        assert_eq!(old_proof["frames"][name],proof["frames"][name]);
        preserved.push(name);
    }
    let (adapter_bytes, adapter_dis) = compile(ADAPTER,&adapter().unwrap(),&tools,&work);
    let adapter_proof = inspect_adapter(&adapter_bytes,&adapter_dis).unwrap();
    let combined = proof["conservative_stack_bytes"].as_u64().unwrap()
        + adapter_proof["adapter_stack_bytes"].as_u64().unwrap();
    assert!(combined <= 4096,"complete returned terminal component: {combined}");
    assert!(super::super::phase_selection::inspect(&bytes,&dis).is_err());
    assert!(super::super::returned_view::inspect(&bytes,&dis).is_err());
    assert!(super::super::entry_anchor::inspect(&adapter_bytes,&adapter_dis).is_err());
    assert!(super::super::normalized_view::inspect(&adapter_bytes,&adapter_dis).is_err());
    assert!(super::super::phase_selection::inspect_adapter(&adapter_bytes,&adapter_dis).is_err());
    for role in [ROLE, ADAPTER] {
        let error = crate::systems_tail_linked::prepare(&tools,&work.join(format!("{role}.o")),role).unwrap_err();
        assert!(error.to_string().contains("unqualified object role"));
    }
    assert_eq!(proof["returned_view"]["record_lookup"],false);
    assert_eq!(proof["phase_selection"]["returned_terminal_admission"],false);
    assert_eq!(proof["returned_terminal"]["image_selected"],false);
    fs::write(work.join("component-proof.json"),serde_json::to_vec_pretty(&serde_json::json!({
        "runtime":proof,"adapter":adapter_proof,"combined_stack_bytes":combined,
        "preserved_function_bytes_and_frames":preserved,"new_vm_runs":0})).unwrap()).unwrap();
    eprintln!("returned terminal component: {}",work.display());
}

#[test]
fn returned_terminal_inspection_rejects_local_bypass_and_direct_publication() {
    let tools = crate::LlvmTools::discover(None).unwrap(); let work = work("controls");
    let text = runtime(&owners()).unwrap();
    for (label,needle,replacement,message) in [
        ("context-poison","  %bound = call i1 @t.bindings", "  %illegal = call i64 @d.poison(i64 0,i64 31201)\n  %bound = call i1 @t.bindings", "changed guarded local call closure"),
        ("direct-ack","  call void @t.observe(i64 1,i64 %root)","  store volatile i64 1,ptr getelementptr ([256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 7),align 8\n  call void @t.observe(i64 1,i64 %root)","unqualified direct local reference"),
        ("selector-poison","  call void @r.observe(i64 2,i64 %root,i64 6)","  %illegal = call i64 @d.poison(i64 0,i64 31202)\n  call void @r.observe(i64 2,i64 %root,i64 6)","forbidden selection effect d.poison")
    ] {
        assert_eq!(text.matches(needle).count(),1);
        let altered = text.replacen(needle,replacement,1);
        let (bytes, dis) = compile(&format!("terminal-control-{label}"),&altered,&tools,&work);
        assert!(inspect(&bytes,&dis).unwrap_err().to_string().contains(message));
    }
    fs::write(work.join("control-proof.json"),b"{\"passed\":true,\"compiled_negative_controls\":3,\"new_vm_runs\":0}\n").unwrap();
    eprintln!("returned terminal controls: {}",work.display());
}

fn host_object(text: &str, label: &str, tools: &crate::LlvmTools, work: &Path) -> PathBuf {
    let source = work.join(format!("{label}.ll")); let object = work.join(format!("{label}.o"));
    fs::write(&source,text).unwrap();
    let output = Command::new(tools.tool_path("llc")).args(["-filetype=obj","-O2",
        "-mtriple=x86_64-unknown-linux-gnu","-mattr=-mmx,-sse,-sse2,-avx,-avx2"])
        .arg(&source).arg("-o").arg(&object).output().unwrap();
    assert!(output.status.success(),"{}",String::from_utf8_lossy(&output.stderr));
    let executable = work.join(label);
    let output = Command::new("cc").args(["-std=c11","-O2","-Wall","-Wextra","-Werror","-fno-pie","-no-pie"])
        .arg(work.join("harness.c")).arg(&object).arg("-o").arg(&executable).output().unwrap();
    assert!(output.status.success(),"{}",String::from_utf8_lossy(&output.stderr)); executable
}

#[test]
fn returned_terminal_host_control_flow_preserves_rejection_and_record_before_ack_under_assumptions() {
    let tools = crate::LlvmTools::discover(None).unwrap(); let work = work("host");
    let full = runtime(&owners()).unwrap();
    let mut text = "@topal_x86_returned_phase_storage_v1 = global [32 x i64] zeroinitializer,align 64\ndeclare void @topal_x86_returned_process_return_v1()\n".to_owned();
    for (name,signature) in [
        (super::super::returned_view::ENTRY,"i1 (i64,i64,i64)"),("v.header","void ()"),
        ("e.owners","void (i64,ptr)"),("d.local","i64 (ptr,i64)"),("v.quiescent","void (i64,i64)"),
        ("v.word","i64 (i64)"),("d.read","i64 (i64)"),("d.capture","void (ptr)"),
        ("e.snapshot","i1 (i64,i64,i64,ptr)"),("d.local_put","void (ptr,i64,i64)"),
        ("d.cache_ready","i1 ()"),("d.apic","i64 ()"),("d.slot","i64 (i64)"),
        ("d.route_ready","i1 (i64)"),("d.frame","i1 (i64,i64,i64)"),("d.poison","i64 (i64,i64)"),
        ("d.record","void (i64,i64,i64,i64,ptr)"),("d.or","i64 (i64,i64)"),
        ("topal_x86_boot_domain_observe_v1","void (i64,i64)"),("d.notify_and_wait","void (i64)"),
        ("topal_x86_boot_domain_context_rejected_v1","void (i64,i64,i64)"),
        ("d.park","void ()"),(super::super::HANDLER,"void (i64,i64)")
    ] {
        let (result,args) = signature.split_once(' ').unwrap(); text += &format!("declare {result} @{name}{args}\n");
    }
    for name in ["r.observe","r.bindings",super::super::phase_selection::ENTRY,"t.bindings","t.observe","t.context",ENTRY] {
        text += &function(&full,name);
    }
    fs::write(work.join("harness.c"),include_str!("../../../linux-kernel/tools/user-memory/returned_terminal_component.c")).unwrap();
    let executable = host_object(&text,"host",&tools,&work);
    for case in 0..19 {assert!(Command::new(&executable).arg(case.to_string()).status().unwrap().success(),"host case {case}");}
    let mut controls = Vec::new();
    for (label,needle,replacement,case) in [
        ("purpose","ptr %out,i64 12,i64 5","ptr %out,i64 12,i64 4",0),
        ("ack-order","  %first = call i64 @d.poison","  %early_ack = call i64 @d.or(i64 7,i64 1)\n  %first = call i64 @d.poison",0),
        ("local-bypass","  br i1 %current,label %admit,label %bad","  br label %admit",17)
    ] {
        assert_eq!(text.matches(needle).count(),1);
        let bad = host_object(&text.replacen(needle,replacement,1),label,&tools,&work);
        let result = Command::new(&bad).arg(case.to_string()).output().unwrap();
        assert!(!result.status.success(),"negative control {label} unexpectedly passed");
        fs::write(work.join(format!("{label}.stderr")),result.stderr).unwrap(); controls.push(label);
    }
    fs::write(work.join("host-proof.json"),serde_json::to_vec_pretty(&serde_json::json!({
        "passed":true,"cases":19,"executed_negative_controls":controls,"new_vm_runs":0,
        "assumed_view_owner_route_cpu_predicates":true,"native_kernel_qualification":false,
        "source_sha256":crate::artifact::sha256(text.as_bytes()),
        "executable_sha256":crate::artifact::sha256(&fs::read(executable).unwrap())})).unwrap()).unwrap();
    eprintln!("returned terminal host: {}",work.display());
}

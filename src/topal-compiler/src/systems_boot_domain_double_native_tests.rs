//! TOPAL-SYSTEMS-BOOT-DOMAIN-DOUBLE-FAULT-NATIVE-001 component checks.
//! Never link or run a guest here. No host code invokes the diagnostic.
use super::*;
use serde_json::json;
use std::{fs, path::Path};

fn compile(role: &str, text: &str, tools: &crate::LlvmTools, work: &Path) -> (Vec<u8>, String) {
    crate::systems_frame_publication::compile(role, text, tools, work).unwrap();
    (
        fs::read(work.join(format!("{role}.o"))).unwrap(),
        fs::read_to_string(work.join(format!("{role}-disassembly.stdout.log"))).unwrap(),
    )
}

#[test]
fn double_native_rejects_missing_ambiguous_or_excessive_evidence() {
    assert!(replace("absent".into(), "expected", "new").is_err());
    assert!(replace("x x".into(), "x", "new").is_err());
    let mut graph = json!({"calls":{"first":["checked"],"second":[]}});
    assert!(only_caller(&graph, "checked", "first"));
    assert!(!only_caller(&graph, "missing", "first"));
    graph["calls"]["second"] = json!(["checked"]);
    assert!(!only_caller(&graph, "checked", "first"));
    graph["calls"]["second"] = json!(null);
    assert!(!only_caller(&graph, "checked", "first"));
    graph["calls"]["second"] = json!([null]);
    assert!(!only_caller(&graph, "checked", "first"));

    let adapter = json!({"adapter_stack_bytes":64});
    let runtime = json!({"conservative_stack_bytes":3904});
    assert_eq!(combined_stack(&runtime, &adapter).unwrap(), 3968);
    for bytes in [
        json!(0),
        json!(3905),
        json!(u64::MAX),
        json!(false),
        json!(null),
    ] {
        assert!(combined_stack(&json!({"conservative_stack_bytes":bytes}), &adapter).is_err());
    }
    assert!(combined_stack(&runtime, &json!({})).is_err());
    assert!(combined_stack(&runtime, &json!({"adapter_stack_bytes":0})).is_err());
}

#[test]
fn double_native_components_are_closed_and_distinct_from_the_original_user_path() {
    let checked = crate::systems_frame_policy_binding::check(
        &crate::systems_frame_target::root_tests::root(),
        &crate::systems_frame_target::root_tests::input(),
    )
    .unwrap();
    let (_, mut owners) =
        crate::systems_artifact::generate_frame_user_extent_root(&checked).unwrap();
    let original = super::super::user_probe::llvm(&owners).unwrap();
    let initial = super::super::runtime_for(Some(&owners)).unwrap();
    let prepared = constructor(&owners).unwrap();
    let checked_runtime = runtime(&owners).unwrap();
    owners.roles[3].pins = 1;
    assert!(constructor(&owners).is_err() && runtime(&owners).is_err());
    assert!(!original.contains("@p.df."));
    assert!(!initial.contains("@d.df."));
    assert!(initial.contains("%wanted = sub i64 %top,56\n"));
    assert!(checked_runtime.contains("%wanted = sub i64 %top,184\n"));
    assert!(
        checked_runtime.contains("%idt = select i1 %is_ap,i64 %secondary_idt,i64 %original_idt")
    );
    assert!(checked_runtime.contains(
        "br i1 %route,label %check_view,label %bad\ncheck_view:\n  %view_ok = call i1 @d.df.check()\n  br i1 %view_ok,label %interpret,label %bad"
    ));
    let wait = "define internal void @p.domain.user_wait()";
    let first = original
        .split_once(wait)
        .unwrap()
        .1
        .split_once("\nfault:")
        .unwrap()
        .0;
    assert_eq!(
        prepared
            .split_once(wait)
            .unwrap()
            .1
            .split_once("\nfault:")
            .unwrap()
            .0,
        first
    );
    let mut ordered = prepared
        .split_once("define internal void @p.df.prepare()")
        .unwrap()
        .1;
    for step in [
        "call void @p.c.snapshot(i1 false)",
        "call void @p.zero(i64 %base,i64 1024)",
        "call void @p.write(i64 %destination,i64 %value)",
        "call void @p.write(i64 %lo_at,i64 %lower)",
        "call void @p.write(i64 %hi_at,i64 %upper)",
        "%valid = call i1 @p.df.check()",
        "call void @p.require(i1 %valid,i64 621)",
        "ret void",
    ] {
        ordered = ordered.split_once(step).expect(step).1;
    }

    let tools = crate::LlvmTools::discover(None).unwrap();
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../linux-kernel/.cache/x86_64");
    fs::create_dir_all(&root).unwrap();
    let work = root.join(format!("double-view-{}-{nonce}", std::process::id()));
    fs::create_dir(&work).unwrap();
    let (bytes, dis) = compile(CONSTRUCTOR, &prepared, &tools, &work);
    let constructor = inspect_constructor(&bytes, &dis).unwrap();
    assert!(super::super::super::participant_entry::inspect_user_domain(&bytes, &dis).is_err());
    let (bytes, dis) = compile(ROLE, &checked_runtime, &tools, &work);
    let runtime = inspect_runtime(&bytes, &dis).unwrap();
    assert!(super::super::inspect_runtime(&bytes, &dis).is_err());
    let (bytes, dis) = compile(ADAPTER, &adapter().unwrap(), &tools, &work);
    let adapter = inspect_adapter(&bytes, &dis).unwrap();
    let stack = combined_stack(&runtime, &adapter).unwrap();
    let vectors = inspect_vectors(&super::super::retained_entry::vectors().unwrap()).unwrap();
    let probe = inspect_probe(&super::super::double_fault::probe().unwrap()).unwrap();
    assert_eq!(contract()["view_offset"], 73728);
    assert_eq!(contract()["native_qualified"], false);
    assert_eq!(entry_contract()["native_qualified"], false);
    assert_eq!(constructor["double_fault"], contract());
    assert_eq!(runtime["double_fault"], contract());
    let report = json!({
        "constructor":constructor, "runtime":runtime, "adapter":adapter,
        "entry":entry_contract(), "vectors":vectors, "probe":probe,
        "combined_stack_bytes":stack, "native_qualified":false, "new_vm_runs":0
    });
    fs::write(
        work.join("components.json"),
        serde_json::to_vec_pretty(&report).unwrap(),
    )
    .unwrap();
    eprintln!("double fault components: {}", work.display());
}

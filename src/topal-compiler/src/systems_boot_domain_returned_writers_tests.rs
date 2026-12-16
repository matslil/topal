//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-WRITERS-001. Object evidence, no native claims.
use super::*;
use std::fs;

fn owners() -> Owners {
    use crate::systems_frame_ownership::Purpose as P;
    use crate::systems_user_extent::Owner;
    let roles = [
        (5, 1, P::BootstrapHierarchy),
        (5, 1, P::StaticImageHierarchy),
        (1, 1, P::StaticImageLeaf),
        (503, 1, P::StaticImagePayload),
        (2, 2, P::StaticImageStack),
    ].into_iter().enumerate().map(|(slot, (count, pins, purpose))| Owner {
        slot: slot as u64, count, alignment: 1, pins, purpose,
    }).collect::<Vec<_>>();
    Owners {root_object_sha256: "a".repeat(64), token_bytes: 120,
        bootstrap: roles[0], roles: roles[1..].try_into().unwrap()}
}

fn inspect_selection(selection: Selection) {
    let text = runtime(&owners(), selection).unwrap();
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(ROLE, &text, &tools, &work.0).unwrap();
    let bytes = fs::read(work.0.join(format!("{ROLE}.o"))).unwrap();
    let disassembly = fs::read_to_string(work.0.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    assert!(super::super::inspect_runtime(&bytes, &disassembly).is_err());
    assert!(super::super::inspect_syscall_runtime(&bytes, &disassembly).is_err());
    let proof = super::super::inspect_returned_writer_runtime(&bytes, &disassembly).unwrap();
    assert_eq!(proof["returned_writer_runtime"], true);
    assert_eq!(proof["expired_rejection_site"], selection == Selection::ExpiredRejection);
    assert_eq!(proof["source_argument_and_alignment_bytes"], 112);
    assert!(proof["conservative_stack_bytes"].as_u64().unwrap() <= 4096);
    assert_eq!(proof["returned_terminal_admission"], false);
    assert_eq!(proof["calls"]["v.require"], serde_json::json!(["d.park", "v.observe"]));
    // Walk the compiled call graph, rather than trusting source spelling:
    // qualification before record lookup cannot transitively read/write it,
    // publish a reason, poison the domain or acknowledge terminal membership.
    let calls = proof["calls"].as_object().unwrap();
    let mut pending = vec!["v.view"];
    let mut seen = std::collections::BTreeSet::new();
    while let Some(name) = pending.pop() {
        if !seen.insert(name) {continue;}
        assert!(!["v.word", "v.put", "v.transition", "d.poison", "d.record", "d.notify_and_wait",
            super::super::ABORT].contains(&name));
        pending.extend(calls[name].as_array().unwrap().iter().map(|v|v.as_str().unwrap()));
    }
    assert!(seen.contains("v.tables") && seen.contains("d.owner"));
    assert_eq!(proof["calls"]["v.prepared"], serde_json::json!(["d.local", "v.require"]));
}

#[test]
fn returned_writers_healthy_closure_preserves_prelookup_checks_and_stack_budget() {
    inspect_selection(Selection::Healthy);
}

#[test]
fn returned_writers_expired_selection_is_separate_from_old_runtime_admission() {
    inspect_selection(Selection::ExpiredRejection);
}

#[test]
#[ignore = "requires bounded complete image construction; launches no VM"]
fn returned_writers_construct_both_selections_and_preserve_content_image() {
    for selection in [Selection::Healthy, Selection::ExpiredRejection] {
        let build = super::super::native_tests::prepare_returned_writer_fixture(selection);
        let contract: serde_json::Value = serde_json::from_slice(
            &fs::read(build.join("boot-domain-contract.json")).unwrap()).unwrap();
        assert_eq!(contract["schema"], "topal.boot-domain.returned-writer-fixture.x86_64/1");
        assert_eq!(contract["returned_writers"], super::contract(selection));
        eprintln!("returned writers build-only {selection:?}: {}", build.display());
    }
    let content = super::super::native_tests::prepare_returned_content_fixture();
    let repo = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let prior: serde_json::Value = serde_json::from_slice(&fs::read(repo.join(
        "linux-kernel/tools/user-memory/results/stage-4-returned-record-content.json")).unwrap()).unwrap();
    for name in ["kernel.elf", "bzImage"] {
        let bytes = fs::read(content.join(name)).unwrap();
        let old = &prior["artifacts"][name];
        assert_eq!(crate::artifact::sha256(&bytes), old["sha256"].as_str().unwrap());
        assert_eq!(bytes.len() as u64, old["bytes"].as_u64().unwrap());
    }
    eprintln!("returned writers unchanged content: {}", content.display());
}

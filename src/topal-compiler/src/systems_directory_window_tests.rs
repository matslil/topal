//! TK-VFS-DIRECTORY-WINDOW-001 and TOPAL-SYSTEMS-NUMERIC-ARRAYS-001.
use super::*;
use std::io::Write;
use std::process::{Command, Stdio};

const READER: &str = include_str!("../../../linux-kernel/kernel/vfs/directory.t");

#[test]
fn adapter_links_only_the_requested_prefix_in_order() {
    let component = emit_systems_directory_window_component(READER).unwrap();
    let bridge = component
        .llvm
        .split_once("@topal_directory_window_component_v1(")
        .unwrap()
        .1;
    let (entry, rest) = bridge.split_once("excess:\n").unwrap();
    assert!(
        entry.starts_with(
            "[64 x i16] %widths, i64 %count, i64 %start, i64 %requested, i64 %staging)"
        )
    );
    assert!(entry.contains("switch i64 %count, label %excess"));
    assert_eq!(entry.matches(", label %prepend").count(), 64);
    assert!(entry.contains("i64 0, label %invoke"));
    let (excess, _) = rest.split_once("prepend63:\n").unwrap();
    assert!(excess.contains("zeroinitializer, i64 %start, 0"));
    assert!(excess.contains("ret { i64, i64, i1, i1, i1 } %rejected"));
    assert!(!excess.contains("call "));
    for index in 0..64 {
        let length = index + 1;
        assert!(entry.contains(&format!("i64 {length}, label %prepend{index}\n")));
        let block = rest.split_once(&format!("prepend{index}:\n")).unwrap().1;
        let (body, target) = block.split_once("br label %").unwrap();
        assert!(body.contains(&format!(
            "%raw{index} = extractvalue [64 x i16] %widths, {index}\n"
        )));
        assert!(body.contains(&format!("%unsigned{index} = zext i16 %raw{index} to i64")));
        assert!(body.contains(&format!(
            "%width{index} = call ptr @topal.window.runtime.int.from.u64(i64 %unsigned{index})"
        )));
        assert!(body.contains(&format!("store ptr %width{index}, ptr %node{index},")));
        assert!(body.contains(&format!(
            "%link{index} = getelementptr i8, ptr %node{index}, i64 8"
        )));
        if length == 64 {
            assert!(body.contains("store ptr null, ptr %link63"));
        } else {
            assert!(body.contains(&format!(
                "%tail{index} = phi ptr [null, %entry], [%node{length}, %prepend{length}]"
            )));
            assert!(body.contains(&format!("store ptr %tail{index}, ptr %link{index},")));
        }
        let destination = if index == 0 {
            "invoke".into()
        } else {
            format!("prepend{}", index - 1)
        };
        assert_eq!(target.lines().next().unwrap(), destination);
    }
    let invoke = rest.split_once("invoke:\n").unwrap().1;
    assert!(invoke.contains("phi ptr [null, %entry], [%node0, %prepend0]"));
    assert!(
        invoke.contains("(ptr %list, ptr %start.value, ptr %requested.value, ptr %staging.value)")
    );
    for index in 0..5 {
        assert!(invoke.contains(&format!(
            "%field{index} = extractvalue {{ ptr, ptr, i1, i1, i1 }} %result, {index}"
        )));
        if index < 2 {
            assert!(invoke.contains(&format!(
                "%word{index} = call i64 @topal.directory.word(ptr %field{index})"
            )));
            assert!(invoke.contains(&format!(", i64 %word{index}, {index}\n")));
        } else {
            assert!(invoke.contains(&format!(", i1 %field{index}, {index}\n")));
        }
    }
}

#[test]
fn accounts_for_every_width_and_retains_the_ordered_fold() {
    let component = emit_systems_directory_window_component(READER).unwrap();
    assert_eq!(component.source_sha256, sha256(READER.as_bytes()));
    assert_eq!(component.llvm_sha256, sha256(component.llvm.as_bytes()));
    assert_ne!(component.source_sha256, component.checked_client_sha256);
    assert_eq!(
        component.allocation.certificate,
        "topal.directory-window-allocation/1"
    );
    assert!(component.qualification.contains("publication unqualified"));
    // At most three additions per row. All three sums fit a single limb
    // over the input domain. The certificate charges eight 32-byte objects.
    let totals: Vec<u64> = (0..=64)
        .map(|count| 32 + 3 * 24 + count * (24 + 16 + 3 * 8 * 32))
        .collect();
    assert_eq!(component.bytes_by_length, totals);
    assert_eq!(component.allocation.maximum_bytes, totals[64]);
    assert_eq!(component.allocation.maximum_operand_bits, 64);
    assert_eq!(component.allocation.source_evaluation_bytes, 64 * 3 * 256);
    let ir = &component.llvm;
    assert!(ir.contains("target triple = \"x86_64-unknown-none\""));
    assert!(ir.contains("list.fold.loop"));
    assert!(ir.contains("list.fold.visit"));
    let mut verifier = Command::new(crate::LlvmTools::discover(None).unwrap().tool_path("opt"))
        .args(["-passes=verify,globaldce,verify", "-disable-output", "-"])
        .stdin(Stdio::piped())
        .spawn()
        .unwrap();
    verifier
        .stdin
        .take()
        .unwrap()
        .write_all(ir.as_bytes())
        .unwrap();
    assert!(verifier.wait().unwrap().success());
}

#[test]
fn refuses_missing_folds_and_unrepresentable_results() {
    let scan = READER
        .lines()
        .find(|line| line.contains("scan is widths fold"))
        .unwrap();
    for (before, after, reason) in [
        (
            "pub directory-window is",
            "directory-window is",
            "private export",
        ),
        (scan, "  scan is initial", "missing directory width fold"),
        (
            "(start, 0, false, false, false)",
            "(start + 1, 0, false, false, false)",
            "unsigned word range",
        ),
        (
            "seen is index + 1",
            "seen is (index + 1) + 0",
            "allocation exceeds",
        ),
        (
            "  initial is (0, start, 0, true, allowed, false)",
            "  ignored is widths fold 0 { n, w } n + w\n  initial is (0, start, 0, true, allowed, false)",
            "expected tuple directory state",
        ),
    ] {
        let changed = READER.replace(before, after);
        assert_ne!(changed, READER);
        let error = emit_systems_directory_window_component(&changed).unwrap_err();
        assert!(error.to_string().contains(reason), "{error}");
    }
}

#[test]
fn ordinary_numeric_policies_keep_their_existing_subset() {
    use super::super::{
        CompilerSystemsSourceLibraryInterface, CompilerSystemsSourceLibraryRequirement,
        check_numeric_library,
    };

    let source = "use language (version is v0.1)\npub positive? is fn (n : Int) -> Boolean\n  widths : List Int is Entry (n, Empty)\n  size is widths fold 0 { total, w } total + w\n  size > 0\n";
    let error = crate::emit_systems_word_predicate_component(source, "positive?", 1).unwrap_err();
    assert!(
        error.to_string().contains("unqualified ordered List fold"),
        "{error}"
    );
    let requirement = CompilerSystemsSourceLibraryRequirement {
        source: "policy/relative-sleep-deadline.t".into(),
        export: "sleep-deadline".into(),
        interface: CompilerSystemsSourceLibraryInterface::RelativeSleepDeadlineV1,
        stack_limit_bytes: 4096,
        runtime_limit_bytes: Some(65536),
        state_limit_bytes: None,
    };
    let mut input = SystemsSourceLibraryInput {
        source: requirement.source.clone(),
        source_name: requirement.source.clone(),
        text: "use language (version is v0.1)\npub sleep-deadline is fn ((seconds : Nat, nanoseconds : Nat, ticks : Nat, wrapped : Boolean)) -> Int\n  n : Int is seconds\n  n\n".into(),
        modules: Vec::new(),
    };
    check_numeric_library(&requirement, &input).unwrap();
    input.text = input.text.replace(
        "  n\n",
        "  widths : List Int is Entry (n, Empty)\n  widths fold 0 { total, w } total + w\n",
    );
    let error = check_numeric_library(&requirement, &input).err().unwrap();
    assert!(
        error.to_string().contains("unqualified ordered List fold"),
        "{error}"
    );
}

#[test]
fn proof_budget_is_distinct_from_the_invocation_limit() {
    let mut scan = Scan {
        parameter: "widths".into(),
        length: 64,
        folded: false,
        visits: MAX_EXPRESSION_VISITS - 1,
    };
    scan.visit().unwrap();
    assert!(
        scan.visit()
            .unwrap_err()
            .to_string()
            .contains("analysis budget")
    );
}

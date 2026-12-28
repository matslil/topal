//! Isolated compiler evidence for ordinary predicates over unsigned counts.
use super::{
    NumericPolicy, SystemsNumericAllocationBound, SystemsSourceLibraryInput, check_numeric_source,
    invalid,
};
use crate::systems_library::modules::MAX_BYTES;
use crate::{CompileError, artifact::sha256};
use serde::Serialize;

/// One checked source closure and its LLVM. No kernel artifact accepts this record.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct SystemsWordPredicateComponent {
    pub schema: String,
    pub qualification: String,
    pub target: String,
    pub source_export: String,
    pub arity: usize,
    pub source_sha256: String,
    pub checked_client_sha256: String,
    pub allocation: SystemsNumericAllocationBound,
    pub llvm_sha256: String,
    pub llvm: String,
}

/// Lower a public Boolean function of one to four `Int` arguments for review.
/// The adapter supplies the full unsigned 64-bit domain for each argument.
///
/// # Errors
///
/// Rejects imports, private or mismatched declarations and source closures
/// outside the bounded numeric profile.
pub fn emit_systems_word_predicate_component(
    source: &str,
    export: &str,
    arity: usize,
) -> Result<SystemsWordPredicateComponent, CompileError> {
    let unit = check_word_source(source, export, NumericPolicy::WordPredicate(arity))?;
    let llvm = crate::codegen::emit_numeric_kernel_library(&unit)?;
    Ok(SystemsWordPredicateComponent {
        schema: "topal.word-predicate-component.x86_64/1".into(),
        qualification: "allocation and IR only, execution and publication unqualified".into(),
        target: "x86_64-unknown-none".into(),
        source_export: export.into(),
        arity,
        source_sha256: sha256(source.as_bytes()),
        checked_client_sha256: sha256(unit.program.source.as_str().as_bytes()),
        allocation: unit.allocation,
        llvm_sha256: sha256(llvm.as_bytes()),
        llvm,
    })
}

pub(super) fn check_word_source(
    source: &str,
    export: &str,
    policy: NumericPolicy,
) -> Result<super::CheckedNumericLibrary, CompileError> {
    let (arity, name) = match policy {
        NumericPolicy::WordPredicate(n) => (n, "predicate"),
        NumericPolicy::WordCount(n) => (n, "count"),
        _ => return Err(invalid("expected a scalar word component")),
    };
    if !(1..=4).contains(&arity) {
        return Err(invalid(format!(
            "word {name} requires one to four arguments"
        )));
    }
    if source.len() > MAX_BYTES {
        return Err(invalid("source snapshot exceeds 1 MiB"));
    }
    if !topal_language::modules::declared_libraries(source).is_empty() {
        return Err(invalid(format!(
            "word {name} component requires a single source without imports"
        )));
    }
    let input = SystemsSourceLibraryInput {
        source: format!("{name}.t"),
        source_name: format!("{name}.t"),
        text: source.into(),
        modules: Vec::new(),
    };
    check_numeric_source(policy, export, &input)
}

#[cfg(test)]
pub(super) fn verify_word_ir(llvm: &str) {
    use std::io::Write;
    use std::process::{Command, Stdio};

    let tools = crate::LlvmTools::discover(None).unwrap();
    let mut verifier = Command::new(tools.tool_path("opt"))
        .args(["-passes=verify,globaldce,verify", "-disable-output", "-"])
        .stdin(Stdio::piped())
        .spawn()
        .unwrap();
    verifier
        .stdin
        .take()
        .unwrap()
        .write_all(llvm.as_bytes())
        .unwrap();
    assert!(verifier.wait().unwrap().success());
}

#[cfg(test)]
mod tests {
    use super::*;

    const DIRECTORY: &str = include_str!("../../../linux-kernel/kernel/vfs/directory.t");
    const SINGLE: &str = "use language (version is v0.1)\npub positive? is fn (count : Int) -> Boolean\n  count > 0\n";

    fn check_predicate(component: &SystemsWordPredicateComponent, source: &str) {
        assert!(
            component
                .qualification
                .contains("execution and publication unqualified")
        );
        assert_eq!(component.source_sha256, sha256(source.as_bytes()));
        assert_eq!(component.llvm_sha256, sha256(component.llvm.as_bytes()));
        assert!(
            component
                .llvm
                .contains("target triple = \"x86_64-unknown-none\"")
        );
        let bridge = component
            .llvm
            .split_once("define i64 @topal_word_predicate_component_v1(")
            .unwrap()
            .1;
        let arguments = (0..component.arity)
            .map(|index| {
                let conversion = format!(
                    "%value{index} = call ptr @topal.word.runtime.int.from.u64(i64 %word{index})"
                );
                assert!(bridge.contains(&conversion));
                format!("ptr %value{index}")
            })
            .collect::<Vec<_>>()
            .join(", ");
        let call = bridge
            .lines()
            .find(|line| line.contains("call fastcc i1 @topal.predicate."))
            .unwrap();
        assert!(call.ends_with(&format!("({arguments})")));
        assert!(bridge.contains("%answer = zext i1 %result to i64\n  ret i64 %answer"));
        verify_word_ir(&component.llvm);
    }

    #[test]
    fn block_range_keeps_the_carry_when_checking_partition_capacity() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-BLOCK-READ-001
        const BLOCK: &str = include_str!("../../../linux-kernel/kernel/drivers/block-read.t");
        let range = emit_systems_word_predicate_component(BLOCK, "block-range?", 3).unwrap();
        check_predicate(&range, BLOCK);
        assert_eq!(range.allocation.maximum_operand_bits, 65);
        assert_eq!(range.allocation.source_evaluation_bytes, 320);
        assert_eq!(range.allocation.bridge_bytes, 72);
        assert_eq!(range.allocation.maximum_bytes, 424);
    }

    #[test]
    fn elf_page_tickets_keep_both_carries_before_comparing_the_stop() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-LINUX-ELF-TICKET-RANGE-001
        const LOADS: &str = include_str!("../../../linux-kernel/kernel/policy/elf-loads.t");
        let fit = emit_systems_word_predicate_component(LOADS, "page-tickets-fit?", 4).unwrap();
        check_predicate(&fit, LOADS);
        assert_eq!(fit.allocation.maximum_operand_bits, 66);
        assert_eq!(fit.allocation.source_evaluation_bytes, 640);
        assert_eq!(fit.allocation.bridge_bytes, 96);
        assert_eq!(fit.allocation.maximum_bytes, 768);
    }

    #[test]
    fn block_transfer_preserves_the_segment_product_and_both_byte_bounds() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-VIRTIO-CONFIG-001
        const CONFIG: &str = include_str!("../../../linux-kernel/kernel/transport/virtio-config.t");
        let fit = emit_systems_word_predicate_component(CONFIG, "transfer-fits?", 4).unwrap();
        check_predicate(&fit, CONFIG);
        // The product can need 128 bits. The two independent additions
        // account for header plus status and writable status alone.
        assert_eq!(fit.allocation.maximum_operand_bits, 128);
        assert_eq!(fit.allocation.source_evaluation_bytes, 960);
        assert_eq!(fit.allocation.bridge_bytes, 96);
        assert_eq!(fit.allocation.maximum_bytes, 1088);
    }

    #[test]
    fn directory_predicates_use_the_full_domain_and_ordered_arguments() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-VFS-DIRECTORY-PREDICATES-001
        let fit = emit_systems_word_predicate_component(DIRECTORY, "directory-fits?", 4).unwrap();
        let complete =
            emit_systems_word_predicate_component(DIRECTORY, "directory-complete?", 2).unwrap();
        check_predicate(&fit, DIRECTORY);
        check_predicate(&complete, DIRECTORY);
        assert_ne!(fit.checked_client_sha256, complete.checked_client_sha256);
        assert_ne!(fit.llvm_sha256, complete.llvm_sha256);
        assert_eq!(fit.allocation.maximum_operand_bits, 65);
        assert_eq!(fit.allocation.bridge_bytes, 96);
        assert_eq!(fit.allocation.source_evaluation_bytes, 320);
        assert_eq!(fit.allocation.maximum_bytes, 448);
        assert_eq!(complete.allocation.maximum_operand_bits, 64);
        assert_eq!(complete.allocation.bridge_bytes, 48);
        assert_eq!(complete.allocation.maximum_bytes, 80);
    }

    #[test]
    fn descriptor_predicates_account_for_each_normalized_word() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-X64-DESCRIPTOR-ARGUMENTS-001
        const ARGUMENTS: &str =
            include_str!("../../../linux-kernel/kernel/arch/x86_64/vfs/descriptor-arguments.t");
        let flags = emit_systems_word_predicate_component(ARGUMENTS, "dup3-flags?", 1).unwrap();
        let valid = emit_systems_word_predicate_component(ARGUMENTS, "dup3-valid?", 3).unwrap();
        check_predicate(&flags, ARGUMENTS);
        check_predicate(&valid, ARGUMENTS);
        assert_ne!(flags.checked_client_sha256, valid.checked_client_sha256);
        assert_ne!(flags.llvm_sha256, valid.llvm_sha256);
        // Each low-word conversion takes a remainder of a full 64-bit input.
        // The validity check can reach both descriptors after checking flags.
        let conversion = (5 * 65 + 24) * 32;
        for (component, words) in [(&flags, 1), (&valid, 3)] {
            let bound = &component.allocation;
            assert_eq!(bound.maximum_operand_bits, 64);
            assert_eq!(bound.source_evaluation_bytes, words * conversion);
            assert_eq!(bound.bridge_bytes, words * 24);
            assert_eq!(bound.maximum_bytes, words * (conversion + 24) + 32);
        }
    }

    fn check_exact_sum(source: &str, name: &str) {
        let range = emit_systems_word_predicate_component(source, name, 2).unwrap();
        check_predicate(&range, source);
        assert_eq!(range.allocation.maximum_operand_bits, 65);
        assert_eq!(range.allocation.bridge_bytes, 48);
        assert_eq!(range.allocation.source_evaluation_bytes, 320);
        assert_eq!(range.allocation.maximum_bytes, 400);
    }

    #[test]
    fn read_admission_keeps_the_carry_before_comparing_the_limit() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-X64-DESCRIPTOR-READ-001
        const ARGUMENTS: &str =
            include_str!("../../../linux-kernel/kernel/arch/x86_64/vfs/descriptor-arguments.t");
        check_exact_sum(ARGUMENTS, "read-range-fits?");
    }

    #[test]
    fn directory_interval_keeps_the_carry_for_the_offset_check() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-X64-DIRECTORY-IO-001
        const ARGUMENTS: &str =
            include_str!("../../../linux-kernel/kernel/arch/x86_64/vfs/descriptor-arguments.t");
        check_exact_sum(ARGUMENTS, "directory-interval-fits?");
    }

    #[test]
    fn cwd_size_includes_the_terminator_without_wrapping() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-LINUX-CWD-DELIVERY-001
        const BOOT: &str = include_str!("../../../linux-kernel/kernel/linux/boot-namespace.t");
        check_exact_sum(BOOT, "boot-cwd-fits?");
    }

    #[test]
    fn file_position_predicates_bound_the_sum_and_unsigned_distance() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-VFS-IMMUTABLE-SEEK-001
        const FILE: &str = include_str!("../../../linux-kernel/kernel/vfs/immutable-file.t");
        let advance = emit_systems_word_predicate_component(FILE, "file-advance-fits?", 3).unwrap();
        let retreat = emit_systems_word_predicate_component(FILE, "file-retreat-fits?", 2).unwrap();
        check_predicate(&advance, FILE);
        check_predicate(&retreat, FILE);
        assert_ne!(advance.checked_client_sha256, retreat.checked_client_sha256);
        assert_ne!(advance.llvm_sha256, retreat.llvm_sha256);
        assert_eq!(advance.allocation.maximum_operand_bits, 65);
        assert_eq!(advance.allocation.bridge_bytes, 72);
        assert_eq!(advance.allocation.source_evaluation_bytes, 320);
        assert_eq!(advance.allocation.maximum_bytes, 424);
        assert_eq!(retreat.allocation.maximum_operand_bits, 64);
        assert_eq!(retreat.allocation.bridge_bytes, 48);
        assert_eq!(retreat.allocation.source_evaluation_bytes, 0);
        assert_eq!(retreat.allocation.maximum_bytes, 80);
    }

    #[test]
    fn dense_extent_predicate_compares_two_whole_words() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-VFS-IMMUTABLE-EXTENT-001
        const FILE: &str = include_str!("../../../linux-kernel/kernel/vfs/immutable-file.t");
        let extent =
            emit_systems_word_predicate_component(FILE, "file-extent-present?", 2).unwrap();
        check_predicate(&extent, FILE);
        assert_eq!(extent.allocation.maximum_operand_bits, 64);
        assert_eq!(extent.allocation.bridge_bytes, 48);
        assert_eq!(extent.allocation.source_evaluation_bytes, 0);
        assert_eq!(extent.allocation.maximum_bytes, 80);
    }

    #[test]
    fn uses_declared_types_and_the_whole_reachable_closure() {
        let single = emit_systems_word_predicate_component(SINGLE, "positive?", 1).unwrap();
        assert_eq!(single.allocation.maximum_bytes, 56);
        verify_word_ir(&single.llvm);
        let source = format!(
            "{SINGLE}\npub fits? is fn ((a : Int, b : Int, c : Int)) -> Boolean\n  positive? (a * b * c)\n"
        );
        let triple = emit_systems_word_predicate_component(&source, "fits?", 3).unwrap();
        assert_eq!(triple.allocation.maximum_operand_bits, 192);
        verify_word_ir(&triple.llvm);
        let excessive = source.replace("a * b * c", "a * b * c * b * a");
        let error = emit_systems_word_predicate_component(&excessive, "fits?", 3).unwrap_err();
        assert!(error.to_string().contains("bit bound"), "{error}");
    }

    #[test]
    fn refuses_unsupported_inputs_before_emission() {
        for arity in [0, 2, 5] {
            assert!(emit_systems_word_predicate_component(SINGLE, "positive?", arity).is_err());
        }
        for (text, message) in [
            (" ".repeat(MAX_BYTES + 1), "exceeds 1 MiB"),
            (
                SINGLE.replace("count > 0", "(count > 0) and (count < 4)"),
                "unqualified Boolean operation And",
            ),
            (
                SINGLE.replace("pub positive?", "positive?"),
                "private export",
            ),
            (
                format!("{SINGLE}\ninitial : Int is 1\n"),
                "runtime source initializers",
            ),
            (
                SINGLE.replace(
                    "pub positive?",
                    "use library support (version is v0.1)\npub positive?",
                ),
                "without imports",
            ),
            (
                SINGLE.replace("Boolean\n  count > 0", "Int\n  count"),
                "Boolean result",
            ),
        ] {
            let error = emit_systems_word_predicate_component(&text, "positive?", 1).unwrap_err();
            assert!(error.to_string().contains(message), "{error}");
        }
        let nat = SINGLE.replace("count : Int", "count : Nat");
        assert!(emit_systems_word_predicate_component(&nat, "positive?", 1).is_err());
    }
}

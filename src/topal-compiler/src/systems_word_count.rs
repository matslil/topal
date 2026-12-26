//! Isolated count computation with a checked scalar result. TK-DEC-399.
use super::{
    K, NumericPolicy, Op, SystemsNumericAllocationBound, Value, predicate::check_word_source,
};
use crate::{CompileError, artifact::sha256};
use num_bigint::BigInt;
use serde::Serialize;
use std::collections::BTreeMap;
use topal_language::compiler::CompilerExpression;

/// Allocation and LLVM evidence only. No library or kernel entry accepts this record.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct SystemsWordCountComponent {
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

/// Check a public count over one to four unrestricted `Int` arguments.
/// Every input and the returned count must fit an unsigned 64-bit word.
///
/// # Errors
///
/// Rejects imports, mismatched signatures, unsupported source, excessive
/// temporary storage or a result without a proof over all input words.
pub fn emit_systems_word_count_component(
    source: &str,
    export: &str,
    arity: usize,
) -> Result<SystemsWordCountComponent, CompileError> {
    let unit = check_word_source(source, export, NumericPolicy::WordCount(arity))?;
    let llvm = crate::codegen::emit_numeric_kernel_library(&unit)?;
    Ok(SystemsWordCountComponent {
        schema: "topal.word-count-component.x86_64/1".into(),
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

// Refine immutable storage identities only within the tested branch.
// Check both branches even when their incoming ranges are disjoint.
pub(super) fn branch(
    test: &CompilerExpression,
    outcome: bool,
    env: &BTreeMap<String, Value>,
) -> Option<BTreeMap<String, Value>> {
    let K::Binary {
        operation,
        left,
        right,
    } = &test.kind
    else {
        return None;
    };
    let K::Local(name) = &left.kind else {
        return None;
    };
    if let (Op::Less, K::Local(other)) = (operation, &right.kind) {
        // TK-DEC-794. x < y implies x <= max(y) - 1. Its negation
        // implies y <= max(x), including equality at the upper end.
        let (small, large) = if outcome {
            (name, other)
        } else {
            (other, name)
        };
        let Value::Number(value) = env.get(small)? else {
            return None;
        };
        let Value::Number(bound) = env.get(large)? else {
            return None;
        };
        let upper = &bound.1 - u8::from(outcome);
        if small == large || upper < value.0 || upper >= value.1 {
            return None;
        }
        let mut branch = env.clone();
        branch.insert(
            small.clone(),
            Value::Number(super::Range(value.0.clone(), upper)),
        );
        return Some(branch);
    }
    if !matches!(&right.kind, K::Int(zero) if zero == &BigInt::from(0)) {
        return None;
    }
    let Value::Number(range) = env.get(name)? else {
        return None;
    };
    let lower = match (operation, outcome) {
        (Op::Greater, true) => BigInt::from(1),
        (Op::GreaterEqual, true) => BigInt::from(0),
        // Excluding zero only proves positivity for a nonnegative input.
        (Op::Equal, false) if range.0 == BigInt::from(0) => BigInt::from(1),
        _ => return None,
    };
    if lower <= range.0 || lower > range.1 {
        return None;
    }
    let mut branch = env.clone();
    branch.insert(
        name.clone(),
        Value::Number(super::Range(lower, range.1.clone())),
    );
    Some(branch)
}

// TK-DEC-795. For n >= 0 and d != 0, 0 <= n % d <= n. Require the
// same directly referenced local on both sides. The caller has already
// checked the divisor and charged both operations at their original widths.
pub(super) fn subtracts_own_remainder(expr: &CompilerExpression) -> bool {
    let K::Binary {
        operation: Op::Subtract,
        left,
        right,
    } = &expr.kind
    else {
        return false;
    };
    let K::Binary {
        operation: Op::Modulo,
        left: dividend,
        ..
    } = &right.kind
    else {
        return false;
    };
    matches!((&left.kind, &dividend.kind), (K::Local(x), K::Local(y)) if x == y)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::systems_numeric_library::predicate::verify_word_ir;

    const DIFFERENCE: &str = "use language (version is v0.1)\n\
        pub amount is fn (size : Int, offset : Int) -> Int\n  remaining is size - offset\n  remaining > 0\n    true then remaining\n    false then 0\n";

    fn compile(source: &str) -> Result<SystemsWordCountComponent, CompileError> {
        emit_systems_word_count_component(source, "amount", 2)
    }

    #[test]
    fn transfer_limit_uses_the_queue_source_and_charges_rounding() {
        // TK-DEC-795, TK-VIRTIO-CONFIG-001, TOPAL-SYSTEMS-NUMERIC-RUNTIME-001
        let config = include_str!("../../../linux-kernel/kernel/transport/virtio-config.t");
        let checked = emit_systems_word_count_component(config, "transfer-limit", 4).unwrap();
        assert_eq!(checked.source_sha256, sha256(config.as_bytes()));
        assert_eq!(checked.llvm_sha256, sha256(checked.llvm.as_bytes()));
        assert_eq!(checked.target, "x86_64-unknown-none");
        assert_eq!(checked.allocation.maximum_operand_bits, 128);
        // Reserve status, check one block, recompute the segment product,
        // take a full-width remainder, then subtract it.
        let evaluation = 256 + 960 + 320 + 349 * 32 + 256;
        assert_eq!(checked.allocation.source_evaluation_bytes, evaluation);
        assert_eq!(checked.allocation.bridge_bytes, 96);
        assert_eq!(checked.allocation.header_bytes, 32);
        assert_eq!(checked.allocation.maximum_bytes, 13088);
        verify_word_ir(&checked.llvm);

        // Check the precise upper endpoint using the ordinary result guard.
        // One-byte units can attain the chain ceiling, so no extra byte fits.
        let add = |extra| {
            let source = format!(
                "{config}\npub amount is fn ((a : Int, b : Int, c : Int, d : Int)) -> Int\n  (transfer-limit (a, b, c, d)) + {extra}\n"
            );
            check_word_source(&source, "amount", NumericPolicy::WordCount(4)).map(|_| ())
        };
        let headroom = u64::MAX - ((1 << 32) - 17);
        add(headroom).unwrap();
        assert!(
            add(headroom + 1)
                .unwrap_err()
                .to_string()
                .contains("outside unsigned word range")
        );
    }

    #[test]
    fn rounding_requires_the_same_nonnegative_dividend() {
        // TOPAL-NUM-INT-MODULO-001, TOPAL-SYSTEMS-NUMERIC-RUNTIME-001
        let source = "use language (version is v0.1)
pub amount is fn (a : Int, b : Int) -> Int
  b = 0
    true then 0
    false then a - (a % b)
";
        let checked = compile(source).unwrap();
        assert_eq!(checked.allocation.source_evaluation_bytes, 349 * 32 + 256);
        verify_word_ir(&checked.llvm);
        let signed = "use language (version is v0.1)
pub amount is fn (a : Int, b : Int) -> Int
  n is a - b
  n = 0
    true then 0
    false then n - (n % 2)
";
        for invalid in [
            signed.to_owned(),
            source.replace("a % b", "b % 256"),
            source.replace("a - (a % b)", "(a - (a % b)) + 1"),
        ] {
            let error = compile(&invalid).unwrap_err();
            assert!(
                error.to_string().contains("outside unsigned word range"),
                "{invalid}: {error}"
            );
        }
        // Testing b cannot establish that the divisor a is nonzero.
        assert!(compile(&source.replace("a % b", "b % a")).is_err());
    }

    #[test]
    fn minimum_bounds_only_the_smaller_local_and_keeps_equality() {
        // TK-DEC-794, TOPAL-SYSTEMS-NUMERIC-RUNTIME-001
        let source = "use language (version is v0.1)
minimum is fn (x : Int, y : Int) -> Int
  x < y
    true then x
    false then y
pub amount is fn (a : Int, b : Int) -> Int
  minimum (a * b, 4294967279)
";
        for args in ["a * b, 4294967279", "4294967279, a * b"] {
            let bounded = source.replace("a * b, 4294967279", args);
            let checked = compile(&bounded).unwrap();
            assert_eq!(checked.allocation.maximum_operand_bits, 128);
            assert_eq!(checked.allocation.source_evaluation_bytes, 320);
            verify_word_ir(&checked.llvm);
            let maximum = bounded.replace("x < y", "y < x");
            assert!(
                compile(&maximum)
                    .unwrap_err()
                    .to_string()
                    .contains("outside unsigned word range")
            );
        }
        // At x = y = 1 the false arm must retain 1. The sum overflows.
        let equal = source.replace("true then x", "true then 0").replace(
            "minimum (a * b, 4294967279)",
            "(minimum (1, a * b)) + 18446744073709551615",
        );
        assert!(
            compile(&equal)
                .unwrap_err()
                .to_string()
                .contains("outside unsigned word range")
        );
    }

    #[test]
    fn file_read_size_uses_the_complete_owner_source() {
        // TK-VFS-READ-COUNT-001, TOPAL-SYSTEMS-NUMERIC-RUNTIME-001
        let file = include_str!("../../../linux-kernel/kernel/vfs/immutable-file.t");
        let checked = emit_systems_word_count_component(file, "file-read-size", 4).unwrap();
        assert_eq!(checked.source_sha256, sha256(file.as_bytes()));
        assert_eq!(checked.source_export, "file-read-size");
        assert_eq!(checked.arity, 4);
        assert_eq!(checked.target, "x86_64-unknown-none");
        assert_eq!(checked.allocation.bridge_bytes, 96);
        assert_eq!(checked.allocation.maximum_operand_bits, 64);
        assert_eq!(checked.allocation.source_evaluation_bytes, 256);
        assert_eq!(checked.allocation.header_bytes, 32);
        assert_eq!(checked.allocation.maximum_bytes, 384);
        let bridge = checked
            .llvm
            .split_once("define i64 @topal_word_count_component_v1(")
            .unwrap()
            .1;
        for i in 0..4 {
            assert!(bridge.contains(&format!(
                "%value{i} = call ptr @topal.count.runtime.int.from.u64(i64 %word{i})"
            )));
        }
        assert!(bridge.contains("(ptr %value0, ptr %value1, ptr %value2, ptr %value3)"));
        verify_word_ir(&checked.llvm);
    }

    #[test]
    fn exact_difference_and_checked_result() {
        // TOPAL-SYSTEMS-NUMERIC-RUNTIME-001, TK-DEC-399
        let result = compile(DIFFERENCE).unwrap();
        assert_eq!(result.source_sha256, sha256(DIFFERENCE.as_bytes()));
        assert_eq!(result.llvm_sha256, sha256(result.llvm.as_bytes()));
        assert_eq!(
            result.allocation.certificate,
            "topal.word-count-allocation/1"
        );
        assert_eq!(result.allocation.maximum_operand_bits, 64);
        assert_eq!(result.allocation.source_evaluation_bytes, 256);
        assert_eq!(result.allocation.bridge_bytes, 48);
        assert_eq!(result.allocation.maximum_bytes, 336);
        assert!(
            result
                .qualification
                .contains("execution and publication unqualified")
        );
        let llvm = &result.llvm;
        verify_word_ir(llvm);
        let bridge = llvm
            .split_once("define i64 @topal_word_count_component_v1(")
            .unwrap()
            .1;
        assert!(bridge.starts_with("i64 %word0, i64 %word1)"));
        assert!(bridge.contains("call fastcc ptr @topal.measure."));
        assert!(bridge.contains("(ptr %value0, ptr %value1)"));
        assert!(bridge.contains("call i64 @topal.count.word(ptr %result)"));
        let reader = bridge
            .split_once("define internal i64 @topal.count.word(")
            .unwrap()
            .1;
        let (zero, number) = reader.split_once("number:\n").unwrap();
        assert!(zero.contains("br i1 %canonical, label %return.zero, label %invalid"));
        assert!(zero.contains("ret i64 0"));
        assert!(!zero.contains("load i32"));
        assert!(number.contains("icmp eq i64 %count.sign, 0"));
        assert!(number.contains("icmp ule i64 %count.length, 2"));
        assert!(
            number.contains("br i1 %count.high.nonzero, label %count.high.valid, label %invalid")
        );
        assert!(number.contains("icmp uge i64 %count.value, 1"));
        assert!(number.contains("call void @topal_kernel_numeric_abort_v1()"));
    }

    #[test]
    fn positive_fact_is_local_to_one_binding_and_branch() {
        let equal = DIFFERENCE.replace("remaining > 0", "remaining >= 0");
        let a = compile(DIFFERENCE).unwrap();
        let b = compile(&equal).unwrap();
        assert_ne!(a.checked_client_sha256, b.checked_client_sha256);
        assert_ne!(a.llvm_sha256, b.llvm_sha256);
        verify_word_ir(&b.llvm);
        for source in [
            DIFFERENCE.replace("false then 0", "false then remaining"),
            DIFFERENCE.replace("remaining > 0", "offset > 0"),
            DIFFERENCE.replace("remaining > 0", "remaining < 0"),
            DIFFERENCE.replace("true then remaining", "true then remaining + 1"),
            DIFFERENCE.replace("false then 0", "false then 18446744073709551616"),
        ] {
            let error = compile(&source).unwrap_err();
            assert!(
                error.to_string().contains("outside unsigned word range"),
                "{error}"
            );
        }
    }

    #[test]
    fn signed_paths_charge_each_operation_and_reject_unproven_lower_bounds() {
        let strict = DIFFERENCE.replace("true then remaining", "true then remaining - 1");
        let two = compile(&strict).unwrap();
        assert_eq!(two.allocation.source_evaluation_bytes, 512);
        assert_eq!(two.allocation.maximum_bytes, 592);
        verify_word_ir(&two.llvm);
        let inclusive = strict.replace("remaining > 0", "remaining >= 0");
        assert!(
            compile(&inclusive)
                .unwrap_err()
                .to_string()
                .contains("outside unsigned word range")
        );

        // The extra carry exists even though the result is a single byte.
        let wide = "use language (version is v0.1)\npub amount is fn (a : Int, b : Int) -> Int\n  (a + b) % 256\n";
        let checked = compile(wide).unwrap();
        assert_eq!(checked.allocation.maximum_operand_bits, 65);
        verify_word_ir(&checked.llvm);
        let expensive = ["(a % 256)"; 7].join(" + ");
        let excessive = wide.replace("(a + b) % 256", &expensive);
        assert!(
            compile(&excessive)
                .unwrap_err()
                .to_string()
                .contains("allocation exceeds")
        );
    }

    #[test]
    fn proof_budget_is_separate_from_runtime_storage() {
        let unit = check_word_source(DIFFERENCE, "amount", NumericPolicy::WordCount(2)).unwrap();
        let mut bounds = super::super::Bounds {
            word_count: true,
            visits: 65536,
            ..Default::default()
        };
        let error = bounds
            .expression(&unit.program.main.result, &BTreeMap::new())
            .err()
            .unwrap();
        assert!(
            error
                .to_string()
                .contains("word count allocation proof budget")
        );
    }

    #[test]
    fn rejects_wrong_inputs_and_retains_predicate_limits() {
        for arity in [0, 1, 3, 5] {
            assert!(emit_systems_word_count_component(DIFFERENCE, "amount", arity).is_err());
        }
        let restricted = DIFFERENCE.replace("size : Int", "size : Nat");
        assert!(compile(&restricted).is_err());
        let initializer = DIFFERENCE.replace("pub amount", "bound is 4\npub amount");
        assert!(
            compile(&initializer)
                .unwrap_err()
                .to_string()
                .contains("initializers")
        );
        let source = DIFFERENCE.replace("pub amount", "amount");
        assert!(
            compile(&source)
                .unwrap_err()
                .to_string()
                .contains("private export")
        );
        let imported = DIFFERENCE.replace(
            "pub amount",
            "use library support (version is v0.1)\npub amount",
        );
        assert!(
            compile(&imported)
                .unwrap_err()
                .to_string()
                .contains("without imports")
        );
        let boolean = "use language (version is v0.1)\npub amount is fn (a : Int, b : Int) -> Boolean\n  (a - b) > 0\n";
        assert!(
            compile(boolean)
                .unwrap_err()
                .to_string()
                .contains("Int result")
        );
        let error =
            super::super::emit_systems_word_predicate_component(boolean, "amount", 2).unwrap_err();
        assert!(
            error.to_string().contains("unqualified numeric operation"),
            "{error}"
        );
    }
}

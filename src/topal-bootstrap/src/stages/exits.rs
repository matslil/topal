//! TOPAL-FUNCTION-RETURN-001. Compare observable results and the
//! unoptimized function body, including evaluation that must be absent.
use super::{check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    decision_subjects(compiler, application);
    operand_exits(compiler, application);
    construction_exits(compiler, application);
}

fn function<'a>(module: &'a str, name: &str) -> &'a str {
    module
        .split_once(&format!("define internal ptr @f.{name}("))
        .expect("missing definition")
        .1
        .split_once("\n}")
        .expect("missing end of function")
        .0
}

fn reject(compiler: &Path, source: &str) {
    let output = run(compiler, source.as_bytes());
    assert_eq!(output.status.code(), Some(65), "{source}");
    assert!(output.stdout.is_empty());
}

// TOPAL-COMPILER-LEXICAL-RETURN-OPERATOR-001,
// TOPAL-COMPILER-LEXICAL-RETURN-CALL-001,
// TOPAL-COMPILER-LEXICAL-RETURN-PRODUCT-001.
fn operand_exits(compiler: &Path, application: &Path) {
    let operator = include_str!("../../../../examples/language/function-return-operator-operand.t");
    let call = include_str!("../../../../examples/language/function-return-call-argument.t");
    let product = include_str!("../../../../examples/language/function-return-product-field.t");
    for (source, result) in [(operator, "(42, 43)\n"), (call, "(42, 43, 44)\n")] {
        check_closed(compiler, application, source, result);
        let ir = translate(compiler, source);
        for (name, count) in [("right-exit", 1), ("left-exit", 0)] {
            let body = function(&ir, name);
            assert_eq!(body.matches("call ptr @f.preceding(").count(), count);
            assert_eq!(body.matches("call ptr @f..int.add(").count(), 1);
            assert_eq!(body.matches("ret ptr").count(), 1);
        }
        assert!(!ir.contains("call ptr @f.combine("));
        assert!(!ir.contains("call ptr @f.identity("));
        assert!(!ir.contains("c\"1000\""));
    }
    check_closed(compiler, application, product, "(42, 43)\n");
    let ir = translate(compiler, product);
    for name in ["tuple-exit", "record-exit"] {
        let body = function(&ir, name);
        assert_eq!(body.matches("call ptr @f.preceding(").count(), 2);
        assert!(!body.contains("@cons"));
    }
    for bad in [
        operator.replace("preceding value +", "missing value +"),
        operator.replace("return value + 1", "return false"),
        call.replace("identity {", "unknown {"),
        call.replace("identity {", "combine {"),
        call.replace("identity {", "identity identity {"),
        call.replace(
            "right-exit is",
            "identity is fn (x : Boolean) -> Boolean\n  x\nright-exit is",
        ),
        product.replace("second is", "first is"),
        product.replace("second is", ""),
        product.replace("preceding value,", "missing,"),
        product.replace("missing-tuple)", ")"),
    ] {
        reject(compiler, &bad);
    }
}

// TOPAL-COMPILER-LEXICAL-RETURN-OPTIONAL-001,
// TOPAL-COMPILER-LEXICAL-RETURN-CONSTRUCTOR-001,
// TOPAL-COMPILER-LEXICAL-RETURN-CHARACTER-001,
// TOPAL-COMPILER-LEXICAL-RETURN-COLLECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-MAP-COLLECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-INFIX-COLLECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-UNORDERED-COLLECT-001.
fn construction_exits(compiler: &Path, application: &Path) {
    let optional =
        include_str!("../../../../examples/language/function-return-optional-constructor.t");
    let map = include_str!("../../../../examples/language/function-return-map-collect.t");
    let infix = include_str!("../../../../examples/language/function-return-infix-collect.t");
    for source in [
        optional,
        map,
        infix,
        include_str!("../../../../examples/language/function-return-list-collect.t"),
        include_str!("../../../../examples/language/function-return-character-constructor.t"),
        include_str!("../../../../examples/language/function-return-unordered-collect.t"),
    ] {
        check_closed(compiler, application, source, "42\n");
        let ir = translate(compiler, source);
        assert!(!ir.contains("%x.abandoned"));
        assert!(!ir.contains("c\"1000\""));
    }
    for constructor in ["Int", "String", "Nat", "Rational"] {
        let source = optional.replace(
            "Optional String is Some",
            &format!("{constructor} is {constructor}"),
        );
        let ir = translate(compiler, &source);
        let body = function(&ir, "answer");
        assert_eq!(body.matches("call ptr @f..int.add(").count(), 1);
        assert_eq!(body.matches("call ptr @flat(").count(), 1);
        assert_eq!(body.matches("call ptr").count(), 2);
        assert!(!body.contains("%x.abandoned"));
    }
    for bad in [
        optional.replace("Some {", "Some Some {"),
        optional.replace("Some {", "Missing {"),
        optional.replace("is Some", ""),
        optional.replace("return value + 1", "return true"),
        map.replace("resolving keep-last", ""),
        map.replace("resolving", "using"),
        map.replace("keep-last", "unknown"),
        map.replace("String, Int", "String, Other"),
        infix.replace("collect Array", "collect Other"),
        infix.replace("1, Int", "invalid, Int"),
        infix.replace("1, Int", "-1, Int"),
    ] {
        reject(compiler, &bad);
    }
}

// TOPAL-COMPILER-LEXICAL-RETURN-DECISION-SUBJECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-EXHAUSTIVE-BOOLEAN-SUBJECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-COMPARISON-DECISION-SUBJECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-COMPLETE-DECISION-SUBJECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-FALLBACK-DECISION-SUBJECT-001.
fn decision_subjects(compiler: &Path, application: &Path) {
    let boolean =
        include_str!("../../../../examples/language/function-return-exhaustive-boolean-subject.t");
    let comparisons =
        include_str!("../../../../examples/language/function-return-comparison-decision-subject.t");
    let fallback =
        include_str!("../../../../examples/language/function-return-fallback-decision-subject.t");
    let complete =
        include_str!("../../../../examples/language/function-return-complete-decision-subject.t");
    for source in [
        include_str!("../../../../examples/language/function-return-decision-subject.t"),
        boolean,
        comparisons,
        fallback,
    ] {
        check_closed(compiler, application, source, "42\n");
        let ir = translate(compiler, source);
        let body = function(&ir, "answer");
        assert_eq!(body.matches("call ptr @f..int.add(").count(), 1);
        assert_eq!(body.matches("ret ptr").count(), 1);
        assert!(!body.contains("br i1"));
        assert!(!ir.contains("c\"1000\""));
    }
    check_closed(compiler, application, complete, "(40, 41, 42)\n");
    for bad in [
        boolean.replace("true then true", "false then true"),
        boolean.replace("true then true", "true then"),
        boolean.replace("return value + 1", "return false"),
        boolean.replace("true then true", "true then true\n    otherwise false"),
        comparisons.replace("    otherwise 2\n", ""),
        comparisons.replace("< 0 then", "< then"),
        fallback.replace("otherwise 2", "otherwise"),
        complete.replace("    None then 0\n", ""),
        complete.replace("Some payload", "Some"),
        complete.replace("Entry (first, rest)", "Entry (first)"),
    ] {
        reject(compiler, &bad);
    }
}
